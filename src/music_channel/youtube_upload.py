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


def upload(video_path: Path, title: str, description: str, tags: list[str],
           privacy: str, category_id: str, thumbnail: Path | None = None) -> str:
    youtube = build("youtube", "v3", credentials=get_credentials())
    body = {
        "snippet": {"title": title, "description": description, "tags": tags,
                    "categoryId": category_id},
        # selfDeclaredMadeForKids=False auto-declares "Not made for kids" (COPPA audience), so
        # every upload skips the manual Studio audience step. Music mixes are general-audience.
        "status": {"privacyStatus": privacy, "selfDeclaredMadeForKids": False},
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
            youtube.thumbnails().set(
                videoId=video_id,
                media_body=MediaFileUpload(str(thumbnail), mimetype="image/png"),
            ).execute()
            print(f"[youtube_upload] set custom thumbnail -> {thumbnail.name}")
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
    args = ap.parse_args()

    video_path = Path(args.video)
    md_path = Path(args.metadata) if args.metadata else video_path.with_suffix(".youtube.md")
    if not md_path.exists():
        sys.exit(f"[youtube_upload] {md_path} not found -- run metadata.py first")

    title, description, tags = parse_metadata(md_path)
    thumb = Path(args.thumbnail) if args.thumbnail else None
    video_id = upload(video_path, title, description, tags, args.privacy, args.category_id, thumb)
    print(f"Uploaded video id {video_id} (privacy={args.privacy})")
    print(f"Studio link: https://studio.youtube.com/video/{video_id}/edit")


if __name__ == "__main__":
    main()
