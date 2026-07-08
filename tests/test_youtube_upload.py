"""Tests for src/music_channel/youtube_upload.py parse_metadata.

Pure text parsing of metadata.py's .youtube.md sidecar — no Google API, no network.
"""
import sys
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1] / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from music_channel import youtube_upload


SAMPLE_MD = """# Title

Midnight Drive | Liquid Drum & Bass Mix | Vol 1

# Description

A nocturnal journey through rain-slick streets.

Subscribe if you enjoyed!

Support the channel: https://ko-fi.com/subwavetracks

Tracklist:
0:00 nocturne
3:12 aurora

_Total: 6:24_

#liquiddnb #drumandbass #dnb

# Tags (paste into YouTube Studio's Tags box, comma-separated)

liquid drum and bass, dnb mix, drum and bass mix, night drive
"""


class TestParseMetadata:
    def _write(self, tmp_path, content=SAMPLE_MD):
        p = tmp_path / "video.youtube.md"
        p.write_text(content, encoding="utf-8")
        return p

    def test_extracts_title(self, tmp_path):
        title, _desc, _tags = youtube_upload.parse_metadata(self._write(tmp_path))
        assert title == "Midnight Drive | Liquid Drum & Bass Mix | Vol 1"

    def test_description_includes_blurb(self, tmp_path):
        _title, desc, _tags = youtube_upload.parse_metadata(self._write(tmp_path))
        assert "nocturnal journey" in desc

    def test_description_includes_tracklist(self, tmp_path):
        _title, desc, _tags = youtube_upload.parse_metadata(self._write(tmp_path))
        assert "0:00 nocturne" in desc
        assert "3:12 aurora" in desc

    def test_tags_parsed_as_list(self, tmp_path):
        _title, _desc, tags = youtube_upload.parse_metadata(self._write(tmp_path))
        assert "liquid drum and bass" in tags
        assert "dnb mix" in tags
        assert "night drive" in tags

    def test_tags_stripped_of_whitespace(self, tmp_path):
        _title, _desc, tags = youtube_upload.parse_metadata(self._write(tmp_path))
        assert all(t == t.strip() for t in tags)

    def test_tags_count(self, tmp_path):
        _title, _desc, tags = youtube_upload.parse_metadata(self._write(tmp_path))
        assert len(tags) == 4

    def test_empty_tags_filtered(self, tmp_path):
        md = SAMPLE_MD.replace(
            "liquid drum and bass, dnb mix, drum and bass mix, night drive",
            "alpha, , beta, ",
        )
        _title, _desc, tags = youtube_upload.parse_metadata(self._write(tmp_path, md))
        assert tags == ["alpha", "beta"]

    def test_description_excludes_tags_section(self, tmp_path):
        _title, desc, _tags = youtube_upload.parse_metadata(self._write(tmp_path))
        # the Tags block is a separate section, not in the description
        assert "paste into YouTube" not in desc


class TestModuleConfig:
    def test_scopes_is_full_youtube_scope(self):
        # Phase 5 T2: broadened from youtube.upload-only so playlist writes (playlists.insert,
        # playlistItems.insert) work -- full "youtube" scope is a superset, upload still works.
        assert youtube_upload.SCOPES == ["https://www.googleapis.com/auth/youtube"]

    def test_token_and_secret_paths_at_root(self):
        assert youtube_upload.CLIENT_SECRET_FILE.name == "client_secret.json"
        assert youtube_upload.TOKEN_FILE.name == "token.json"


# ---------------------------------------------------------------------------
# build_body / parse_localization (Phase 4 T5 -- JP localization, --dry-run)
# ---------------------------------------------------------------------------

class TestBuildBody:
    def test_no_localizations_by_default(self):
        body = youtube_upload.build_body("Title", "Desc", ["a", "b"], "private", "10")
        assert "localizations" not in body
        assert body["snippet"]["title"] == "Title"
        assert body["snippet"]["defaultLanguage"] == "en"
        assert body["status"]["privacyStatus"] == "private"
        # Default ON since 2026-07-08 (Phase 6 T1): YouTube's GenAI disclosure page lists
        # "AI generated music" as requiring disclosure regardless of visual realism.
        assert body["status"]["containsSyntheticMedia"] is True

    def test_synthetic_media_flag_can_be_disabled(self):
        body = youtube_upload.build_body("T", "D", [], "private", "10", synthetic_media=False)
        assert body["status"]["containsSyntheticMedia"] is False

    def test_localizations_adds_ja_block(self):
        loc = {"title": "JPタイトル", "description": "JP本文"}
        body = youtube_upload.build_body("T", "D", [], "private", "10", localizations=loc)
        assert body["localizations"] == {"ja": loc}


class TestParseLocalization:
    def test_splits_title_and_description(self, tmp_path):
        p = tmp_path / "ja.txt"
        p.write_text("JPタイトル\n\nJP本文 一行目\nJP本文 二行目\n", encoding="utf-8")
        result = youtube_upload.parse_localization(p)
        assert result["title"] == "JPタイトル"
        assert "JP本文 一行目" in result["description"]
        assert "JP本文 二行目" in result["description"]


# ---------------------------------------------------------------------------
# find_or_create_playlist / add_video_to_playlist (Phase 5 T2 -- no network:
# fakes stand in for googleapiclient's chained .execute()/.list_next() builder pattern)
# ---------------------------------------------------------------------------

class _FakeExec:
    def __init__(self, result):
        self._result = result

    def execute(self):
        return self._result


class _FakePlaylists:
    """Mimics youtube.playlists().list(...)/.list_next(...)/.insert(...) with a single page of
    existing playlists and records any insert() body."""

    def __init__(self, pages):
        self._page = pages[0]  # single-page fake -- pagination termination is the only thing tested
        self.inserted = None

    def list(self, **_kwargs):
        return _FakeExec(self._page)

    def list_next(self, _request, _response):
        return None  # one page only: find_or_create_playlist's while-loop must terminate here

    def insert(self, part, body):  # noqa: ARG002
        self.inserted = body
        return _FakeExec({"id": "new_playlist_id"})


class _FakePlaylistItems:
    def __init__(self):
        self.inserted = None

    def insert(self, part, body):  # noqa: ARG002
        self.inserted = body
        return _FakeExec({"id": "item_id"})


class _FakeYoutube:
    def __init__(self, playlist_pages):
        self._playlists = _FakePlaylists(playlist_pages)
        self._playlist_items = _FakePlaylistItems()

    def playlists(self):
        return self._playlists

    def playlistItems(self):
        return self._playlist_items


class TestFindOrCreatePlaylist:
    def test_finds_existing_playlist_by_title(self):
        yt = _FakeYoutube([{"items": [{"id": "existing_id",
                                        "snippet": {"title": "Mira's Liquid DnB Mixes"}}]}])
        pid = youtube_upload.find_or_create_playlist(yt, "Mira's Liquid DnB Mixes")
        assert pid == "existing_id"
        assert yt._playlists.inserted is None  # never created -- found instead

    def test_creates_when_no_match(self):
        yt = _FakeYoutube([{"items": [{"id": "other_id", "snippet": {"title": "Unrelated"}}]}])
        pid = youtube_upload.find_or_create_playlist(yt, "Night Drive Mixes")
        assert pid == "new_playlist_id"
        assert yt._playlists.inserted["snippet"]["title"] == "Night Drive Mixes"
        assert yt._playlists.inserted["status"]["privacyStatus"] == "public"

    def test_creates_when_no_existing_playlists(self):
        yt = _FakeYoutube([{"items": []}])
        pid = youtube_upload.find_or_create_playlist(yt, "Study & Deep Work Mixes")
        assert pid == "new_playlist_id"


class TestAddVideoToPlaylist:
    def test_builds_correct_playlist_item_body(self):
        yt = _FakeYoutube([{"items": []}])
        youtube_upload.add_video_to_playlist(yt, "PL123", "VID456")
        body = yt._playlist_items.inserted
        assert body["snippet"]["playlistId"] == "PL123"
        assert body["snippet"]["resourceId"] == {"kind": "youtube#video", "videoId": "VID456"}
