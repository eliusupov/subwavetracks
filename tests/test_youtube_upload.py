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

Subscribe if you enjoyed the vibe!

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
    def test_scopes_is_upload_only(self):
        assert youtube_upload.SCOPES == [
            "https://www.googleapis.com/auth/youtube.upload"
        ]

    def test_token_and_secret_paths_at_root(self):
        assert youtube_upload.CLIENT_SECRET_FILE.name == "client_secret.json"
        assert youtube_upload.TOKEN_FILE.name == "token.json"
