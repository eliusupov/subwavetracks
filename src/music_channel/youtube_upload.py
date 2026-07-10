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
import json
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
# Phase 5 T2: broadened from youtube.upload-only to full "youtube" scope so playlist writes
# (playlists.insert / playlistItems.insert) work -- upload still works, this scope is a superset.
# NOTE: an existing token.json minted under the old upload-only scope must be deleted and
# re-consented (see the youtube-upload skill / PHASE_5 T2) -- this constant alone doesn't
# retroactively broaden an already-cached token.
SCOPES = ["https://www.googleapis.com/auth/youtube"]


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
    """Return a YouTube-compliant thumbnail path, keeping the source's NATIVE resolution.
    YouTube accepts **JPG/PNG/GIF/BMP** (WebP rejected), max **2 MB**. We upload the source AS-IS
    at full resolution (a 4K thumbnail is the project standard — never pre-downscale to 720) as long
    as it's already a JPG/PNG under the 2 MB cap. Only if it's too big or a rejected format do we
    re-encode it as a **full-resolution JPEG**, dropping quality until it fits under 2 MB (a 4K
    cover fits ~1.6 MB at q92); a half-size fallback only if even q75 won't fit.
    (NB: YouTube only SERVES up to 1280x720, so it stores/downscales a 4K upload with no *displayed*
    gain — but we honor the full-res source as the project standard.)"""
    from PIL import Image
    cap = 1_950_000  # stay just under YouTube's 2 MB
    if src.suffix.lower() in (".jpg", ".jpeg", ".png") and src.stat().st_size < cap:
        return src
    out = src.with_name(f"{src.stem}_yt.jpg")
    with Image.open(src) as im:
        rgb = im.convert("RGB")
        for q in (95, 92, 90, 88, 85, 82, 80, 75):
            rgb.save(out, "JPEG", quality=q, optimize=True, progressive=True)
            if out.stat().st_size < cap:
                return out
        rgb.resize((rgb.width // 2, rgb.height // 2), Image.LANCZOS).save(
            out, "JPEG", quality=90, optimize=True, progressive=True)
    return out


def parse_localization(path: Path) -> dict:
    """Parse a --localize-ja-file: first line = JP title, blank line, then the JP description body
    (T5 -- driving agent writes natural JP text at metadata time, not a machine translation)."""
    text = path.read_text(encoding="utf-8").strip()
    title, _, desc = text.partition("\n\n")
    return {"title": title.strip(), "description": desc.strip()}


def build_body(title: str, description: str, tags: list[str], privacy: str, category_id: str,
               synthetic_media: bool = True, localizations: dict | None = None) -> dict:
    body = {
        "snippet": {"title": title, "description": description, "tags": tags,
                    "categoryId": category_id, "defaultLanguage": "en"},
        # selfDeclaredMadeForKids=False auto-declares "Not made for kids" (COPPA audience), so
        # every upload skips the manual Studio audience step. Music mixes are general-audience.
        # containsSyntheticMedia=True (default, RE-VERIFIED 2026-07-08 via YouTube's official GenAI
        # disclosure help page, support.google.com/youtube/answer/14328491): the disclosure scope is
        # NOT just "realistic photoreal video" -- the page's own examples table lists "AI generated
        # music" as a standalone item REQUIRING disclosure, separate from the realistic-video
        # examples (a real tennis match, etc). Our anime cover art is unrealistic and exempt on its
        # own, but the AI-PRODUCED MUSIC on every track is not -- so the upload as a whole discloses.
        # The old reasoning (animation + production-tool exemption covers everything) was WRONG per
        # current policy and is superseded. Pass --no-synthetic-media only if a future upload has
        # zero AI-generated audio (e.g. a fully licensed/human track), which doesn't happen today.
        "status": {"privacyStatus": privacy, "selfDeclaredMadeForKids": False,
                    "containsSyntheticMedia": synthetic_media},
    }
    if localizations:   # T5: citypop JP localization -- {"ja": {"title": ..., "description": ...}}
        body["localizations"] = {"ja": localizations}
    return body


def find_or_create_playlist(youtube, name: str, description: str = "") -> str:
    """Find-or-create a playlist by exact title among the authorized user's own playlists
    (Phase 5 T2). Playlists are created PUBLIC with a keyword-bearing description."""
    request = youtube.playlists().list(part="snippet", mine=True, maxResults=50)
    while request is not None:
        response = request.execute()
        for item in response.get("items", []):
            if item["snippet"]["title"] == name:
                return item["id"]
        request = youtube.playlists().list_next(request, response)
    body = {"snippet": {"title": name, "description": description or f"{name} — SUB WAVE TRACKS"},
            "status": {"privacyStatus": "public"}}
    created = youtube.playlists().insert(part="snippet,status", body=body).execute()
    return created["id"]


def add_video_to_playlist(youtube, playlist_id: str, video_id: str) -> None:
    body = {"snippet": {"playlistId": playlist_id,
                         "resourceId": {"kind": "youtube#video", "videoId": video_id}}}
    youtube.playlistItems().insert(part="snippet", body=body).execute()


def upload(video_path: Path, title: str, description: str, tags: list[str],
           privacy: str, category_id: str, thumbnail: Path | None = None,
           synthetic_media: bool = True, localizations: dict | None = None,
           playlists: list[str] | None = None) -> str:
    youtube = build("youtube", "v3", credentials=get_credentials())
    body = build_body(title, description, tags, privacy, category_id, synthetic_media, localizations)
    part = "snippet,status" + (",localizations" if localizations else "")
    media = MediaFileUpload(str(video_path), mimetype="video/mp4", resumable=True)
    request = youtube.videos().insert(part=part, body=body, media_body=media)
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

    # Auto-add to playlists (Phase 5 T2) -- session-time surface (repeat-viewer signal). Best-effort
    # per playlist: one failure (e.g. stale upload-only token scope) must not lose the upload.
    for name in playlists or []:
        try:
            playlist_id = find_or_create_playlist(youtube, name)
            add_video_to_playlist(youtube, playlist_id, video_id)
            print(f"[youtube_upload] added to playlist '{name}'")
        except Exception as e:  # noqa: BLE001
            print(f"[youtube_upload] playlist '{name}' failed ({e}); add it manually in Studio")
    return video_id


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--video", required=True)
    ap.add_argument("--metadata", help="defaults to <video>.youtube.md (metadata.py's output)")
    ap.add_argument("--privacy", choices=["private", "unlisted", "public"], default="private")
    ap.add_argument("--category-id", default="10", help="YouTube category ID, 10 = Music")
    ap.add_argument("--thumbnail", help="custom thumbnail image (e.g. the framed cover PNG); the "
                                        "reliable way to control the thumbnail vs YouTube's auto-pick")
    ap.add_argument("--no-synthetic-media", dest="synthetic_media", action="store_false",
                    help="set the altered/synthetic-content disclosure OFF (containsSyntheticMedia=False). "
                         "Default ON (re-verified 2026-07-08 against YouTube's official GenAI disclosure "
                         "page: 'AI generated music' is listed as requiring disclosure regardless of how "
                         "unrealistic the visuals are). Only pass this for an upload with zero AI-generated "
                         "audio, which doesn't happen on this channel today.")
    ap.set_defaults(synthetic_media=True)
    ap.add_argument("--localize-ja-file", dest="localize_ja_file", default=None,
                    help="citypop JP localization (T5): a file whose first line is the JP title, "
                         "then a blank line, then the JP description body (agent-written, natural "
                         "JP -- not a machine translation). Adds localizations.ja to the request.")
    ap.add_argument("--dry-run", action="store_true",
                    help="build and print the request body JSON, then exit -- no auth, no API call, "
                         "no network. The cheap test hook for this script's request-building logic.")
    ap.add_argument("--playlists", default=None,
                    help="comma-separated playlist names to find-or-create and add this upload to "
                         "(Phase 5 T2, e.g. \"Mira's Liquid DnB Mixes,Night Drive Mixes\"). Needs the "
                         "full 'youtube' OAuth scope -- an old upload-only token.json fails these "
                         "best-effort (the upload itself still succeeds); see the youtube-upload skill.")
    args = ap.parse_args()

    video_path = Path(args.video)
    md_path = Path(args.metadata) if args.metadata else video_path.with_suffix(".youtube.md")
    if not md_path.exists():
        sys.exit(f"[youtube_upload] {md_path} not found -- run metadata.py first")

    title, description, tags = parse_metadata(md_path)
    localizations = parse_localization(Path(args.localize_ja_file)) if args.localize_ja_file else None

    if args.dry_run:
        body = build_body(title, description, tags, args.privacy, args.category_id,
                          synthetic_media=args.synthetic_media, localizations=localizations)
        print(json.dumps(body, ensure_ascii=False, indent=2))
        return

    thumb = Path(args.thumbnail) if args.thumbnail else None
    playlists = [p.strip() for p in args.playlists.split(",") if p.strip()] if args.playlists else None
    video_id = upload(video_path, title, description, tags, args.privacy, args.category_id, thumb,
                      synthetic_media=args.synthetic_media, localizations=localizations,
                      playlists=playlists)
    print(f"Uploaded video id {video_id} (privacy={args.privacy})")
    print(f"Studio link: https://studio.youtube.com/video/{video_id}/edit")


if __name__ == "__main__":
    main()
