"""Upload a compiled mix video to YouTube via the Data API v3 -- PLAN.md Phase 7.

One-time setup (can't be automated -- needs your Google account in a browser):
  1. https://console.cloud.google.com/ -> create/select a project.
  2. APIs & Services > Library -> enable "YouTube Data API v3".
  3. APIs & Services > OAuth consent screen -> User type "External" -> add your own
     Google account under "Test users" (the app stays unverified/"Testing", which is
     fine for a single personal channel).
  4. APIs & Services > Credentials -> Create Credentials > OAuth client ID ->
     Application type **"Desktop app"** (required -- it's what lets the local
     redirect-URI flow below work) -> Download JSON -> save as `client_secret.json`
     in the repo root (already gitignored).

First run opens your default browser for a one-time consent screen; the resulting
token is cached to `token.json` (repo root, gitignored) so later runs skip the
browser. Note: while the OAuth client is in "Testing" status, Google expires the
cached refresh token after ~7 days -- if that happens this script just reopens the
browser for a fresh consent, no manual cleanup needed.

Usage:
  D:/ai-music/.venv/Scripts/python.exe src/music_channel/youtube_upload.py \
      --video output/<session>/videos/Liquid_DnB_Mix_Vol1_Full.mp4 \
      [--metadata <path>.youtube.md] [--privacy private|unlisted|public] \
      [--category-id 10]
Title/description/tags are parsed from metadata.py's <video>.youtube.md sidecar
(default path, override with --metadata). Prints the uploaded video ID + Studio link.
"""
import argparse
import re
import sys
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

ROOT = Path(__file__).resolve().parents[2]
CLIENT_SECRET_FILE = ROOT / "client_secret.json"
TOKEN_FILE = ROOT / "token.json"
SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]


def get_credentials() -> Credentials:
    creds = None
    if TOKEN_FILE.exists():
        creds = Credentials.from_authorized_user_file(str(TOKEN_FILE), SCOPES)
    if creds and creds.expired and creds.refresh_token:
        try:
            creds.refresh(Request())
        except Exception:
            creds = None  # refresh token expired/revoked -- fall through to a fresh consent
    if not creds or not creds.valid:
        if not CLIENT_SECRET_FILE.exists():
            sys.exit(f"[youtube_upload] missing {CLIENT_SECRET_FILE} -- see this script's "
                      "module docstring for the one-time Google Cloud setup steps")
        flow = InstalledAppFlow.from_client_secrets_file(str(CLIENT_SECRET_FILE), SCOPES)
        creds = flow.run_local_server(port=0)
    TOKEN_FILE.write_text(creds.to_json(), encoding="utf-8")
    return creds


def parse_metadata(md_path: Path) -> tuple[str, str, list[str]]:
    """Pull title/description/tags back out of metadata.py's <out>.youtube.md."""
    text = md_path.read_text(encoding="utf-8")
    sections = re.split(r"^# (.+)$", text, flags=re.MULTILINE)[1:]
    blocks = {sections[i].strip(): sections[i + 1].strip() for i in range(0, len(sections), 2)}
    tags_key = next(k for k in blocks if k.startswith("Tags"))
    tags = [t.strip() for t in blocks[tags_key].split(",") if t.strip()]
    return blocks["Title"], blocks["Description"], tags


def _prepare_thumbnail(src: Path) -> Path:
    """Make a YouTube-compliant thumbnail and return its path. YouTube caps thumbnails at
    **1280x720** (its max SERVED size — it re-encodes/downscales anything larger, so 4K gives
    NO displayed gain), **2 MB**, and accepts **JPG/PNG/GIF/BMP only (WebP is REJECTED)**. A 4K
    `framed_cover.png` is ~5 MB → `thumbnails().set` fails outright. So we ALWAYS downscale to a
    **1280x720 lossless PNG** — lossless at the exact display resolution and always well under
    2 MB (~0.7 MB for our covers). Returns the source unchanged only if it's already a small PNG.
    (A 4K JPEG q96 4:4:4 also fits ~1.8 MB and is accepted, but YouTube downscales it anyway, so
    720p PNG is the simpler, max-display-quality choice.)"""
    from PIL import Image
    if src.suffix.lower() == ".png" and src.stat().st_size < 2_000_000:
        with Image.open(src) as im:
            if im.size == (1280, 720):
                return src
    out = src.with_name(f"{src.stem}_yt720.png")
    with Image.open(src) as im:
        im.convert("RGB").resize((1280, 720), Image.LANCZOS).save(out, "PNG", optimize=True)
    return out


def upload(video_path: Path, title: str, description: str, tags: list[str],
           privacy: str, category_id: str, thumbnail: Path | None = None,
           synthetic_media: bool = False) -> str:
    youtube = build("youtube", "v3", credentials=get_credentials())
    body = {
        "snippet": {"title": title, "description": description, "tags": tags,
                    "categoryId": category_id},
        # selfDeclaredMadeForKids=False auto-declares "Not made for kids" (COPPA audience), so
        # every upload skips the manual Studio audience step. Music mixes are general-audience.
        # containsSyntheticMedia=False = the "altered/synthetic content" disclosure, set OFF: our
        # content is clearly-animated anime art + AI-PRODUCED music, which falls under YouTube's
        # animation/unrealistic + production-tool EXEMPTIONS (the disclosure is only required for
        # REALISTIC synthetic media that could mislead). Pass --synthetic-media to flip it True for
        # the rare realistic case (photoreal AI humans, an AI voice imitating a real person).
        "status": {"privacyStatus": privacy, "selfDeclaredMadeForKids": False,
                    "containsSyntheticMedia": synthetic_media},
    }
    media = MediaFileUpload(str(video_path), mimetype="video/mp4", resumable=True)
    request = youtube.videos().insert(part="snippet,status", body=body, media_body=media)
    response = None
    while response is None:
        status, response = request.next_chunk()
        if status:
            print(f"[youtube_upload] {int(status.progress() * 100)}% uploaded")
    video_id = response["id"]

    # Custom thumbnail = the ONLY reliable way to control the thumbnail (YouTube's auto-picks
    # sample ~1/4,1/2,3/4 of the video, never frame 0). Needs a verified channel. Best-effort:
    # a thumbnail failure must not lose the already-uploaded video.
    if thumbnail and thumbnail.exists():
        try:
            thumb = _prepare_thumbnail(thumbnail)   # downscale to compliant 1280x720 PNG
            youtube.thumbnails().set(
                videoId=video_id,
                media_body=MediaFileUpload(str(thumb), mimetype="image/png"),
            ).execute()
            print(f"[youtube_upload] set custom thumbnail -> {thumb.name}")
        except Exception as e:  # noqa: BLE001 -- surface but don't fail the upload
            print(f"[youtube_upload] thumbnail upload failed ({e}); set it manually in Studio")
    return video_id


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--video", required=True)
    ap.add_argument("--metadata", help="defaults to <video>.youtube.md (metadata.py's output)")
    ap.add_argument("--privacy", choices=["private", "unlisted", "public"], default="private")
    ap.add_argument("--category-id", default="10", help="YouTube category ID, 10 = Music")
    ap.add_argument("--thumbnail", help="custom thumbnail image (e.g. the framed cover PNG); the "
                                        "reliable way to control the thumbnail vs YouTube's auto-pick")
    ap.add_argument("--synthetic-media", action="store_true",
                    help="set the altered/synthetic-content disclosure ON (containsSyntheticMedia=True). "
                         "Default OFF: our anime art + AI-produced music is exempt (animation/unrealistic "
                         "+ production-tool). Flip this on only for REALISTIC synthetic media.")
    args = ap.parse_args()

    video_path = Path(args.video)
    md_path = Path(args.metadata) if args.metadata else video_path.with_suffix(".youtube.md")
    if not md_path.exists():
        sys.exit(f"[youtube_upload] {md_path} not found -- run metadata.py first")

    title, description, tags = parse_metadata(md_path)
    thumb = Path(args.thumbnail) if args.thumbnail else None
    video_id = upload(video_path, title, description, tags, args.privacy, args.category_id, thumb,
                      synthetic_media=args.synthetic_media)
    print(f"Uploaded video id {video_id} (privacy={args.privacy})")
    print(f"Studio link: https://studio.youtube.com/video/{video_id}/edit")


if __name__ == "__main__":
    main()
