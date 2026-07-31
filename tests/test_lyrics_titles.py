"""The agent's `=== TITLES === / === LYRICS ===` lyric-file contract, end to end.

Covers ace15.parse_lyrics_text / for_profile, and the full handoff a real run makes:
lyrics file -> generate_one (engine mocked, NO GPU) -> `.lyrictitle` sidecar ->
name_tracks._title_candidates -> _resolve_names. Marker lines must never reach the engine.
"""
import sys
import types
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1] / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from music_channel import ace15, name_tracks, profiles


@pytest.fixture(autouse=True)
def real_is_instrumental(monkeypatch):
    """test_ace15_count_lyrics.py rebinds `ace15.is_instrumental` at module scope and never
    restores it; pin the real one so these tests don't depend on suite ordering."""
    monkeypatch.setattr(ace15, "is_instrumental", profiles.is_instrumental)

WITH_TITLES = (
    "=== TITLES ===\n"
    "your side\n"
    "good morning\n"
    "\n"
    "still yours\n"
    "=== LYRICS ===\n"
    "[Verse]\n"
    "i go to text you good morning\n"
    "[Outro]\n"
)

PLAIN = "[Intro]\n[Verse]\nlate night city glow\n[Outro]\n"


# ---------------------------------------------------------------------------
# parse_lyrics_text
# ---------------------------------------------------------------------------

class TestParseLyricsText:
    def test_markers_present_split_titles_from_lyrics(self):
        out = ace15.parse_lyrics_text(WITH_TITLES)
        assert out["titles"] == ["your side", "good morning", "still yours"]  # blanks dropped
        assert out["lyrics"] == "[Verse]\ni go to text you good morning\n[Outro]"
        assert "===" not in out["lyrics"]

    def test_markers_absent_passes_through_unchanged(self):
        assert ace15.parse_lyrics_text(PLAIN) == PLAIN          # byte-identical, old behaviour

    def test_lyrics_marker_only_strips_the_marker(self):
        out = ace15.parse_lyrics_text("=== LYRICS ===\n" + PLAIN)
        assert out == PLAIN.strip("\n")                          # plain string, no titles
        assert "===" not in out

    def test_legacy_long_marker_is_accepted(self):
        out = ace15.parse_lyrics_text(WITH_TITLES.replace("=== LYRICS ===", "=== LONG ==="))
        assert out["titles"][0] == "your side"
        assert "===" not in out["lyrics"]

    def test_titles_without_lyrics_marker_fails_loudly(self):
        # Half a contract: guessing would either sing the marker block or drop the words.
        with pytest.raises(SystemExit):
            ace15.parse_lyrics_text("=== TITLES ===\none\ntwo\n[Verse]\nsome words\n")

    def test_lyrics_marker_before_titles_marker_fails_loudly(self):
        with pytest.raises(SystemExit):
            ace15.parse_lyrics_text("=== LYRICS ===\nwords\n=== TITLES ===\none\n")

    def test_empty_titles_block_is_just_lyrics(self):
        out = ace15.parse_lyrics_text("=== TITLES ===\n=== LYRICS ===\n[Verse]\nwords\n")
        assert out["titles"] == []                               # falsy -> no sidecar written
        assert out["lyrics"] == "[Verse]\nwords"

    def test_miscased_markers_are_still_recognized(self):
        # A lowercase/mixed-case marker must not fall through to "no markers" — that would sing
        # the literal marker line as a lyric.
        out = ace15.parse_lyrics_text(WITH_TITLES.lower())
        assert out["titles"] == ["your side", "good morning", "still yours"]
        assert "===" not in out["lyrics"]

    def test_load_lyrics_file_reads_through_the_parser(self, tmp_path):
        f = tmp_path / "song.txt"
        f.write_text(WITH_TITLES, encoding="utf-8")
        assert ace15.load_lyrics_file(str(f))["titles"][0] == "your side"


# ---------------------------------------------------------------------------
# for_profile — an instrumental profile must never sing the agent's words
# ---------------------------------------------------------------------------

class TestForProfile:
    def test_vocal_profile_keeps_titles(self, monkeypatch):
        monkeypatch.setenv("ALLOW_VOCALS", "1")
        parsed = ace15.parse_lyrics_text(WITH_TITLES)
        assert ace15.for_profile({"vocal": {"instrumental": False}}, parsed) is parsed

    def test_instrumental_profile_gets_the_token(self, monkeypatch):
        monkeypatch.setenv("ALLOW_VOCALS", "1")
        parsed = ace15.parse_lyrics_text(WITH_TITLES)
        assert ace15.for_profile({"vocal": {"instrumental": True}}, parsed) == "[Instrumental]"


# ---------------------------------------------------------------------------
# End to end: lyrics file -> generate_one (mocked engine) -> sidecar -> naming
# ---------------------------------------------------------------------------

@pytest.fixture()
def fake_acestep(monkeypatch, tmp_path):
    """Stand in for the GPU engine: record the params, write a placeholder audio file."""
    seen = {}

    class GenerationParams:
        def __init__(self, **kw):
            seen.update(kw)

    class GenerationConfig:
        def __init__(self, **kw):
            pass

    class _Result:
        success = True
        status_message = ""
        extra_outputs = {}

        def __init__(self, path):
            self.audios = [{"path": str(path), "params": {}}]

    def generate_music(dit, llm, params=None, config=None, save_dir=None):
        p = Path(save_dir) / "uuid.flac"
        p.write_bytes(b"FLAC")
        return _Result(p)

    mod = types.ModuleType("acestep.inference")
    mod.GenerationParams = GenerationParams
    mod.GenerationConfig = GenerationConfig
    mod.generate_music = generate_music
    monkeypatch.setitem(sys.modules, "acestep", types.ModuleType("acestep"))
    monkeypatch.setitem(sys.modules, "acestep.inference", mod)
    monkeypatch.setattr(ace15, "SCORE_MIN", None)     # skip the PMI scorer (needs the LM)
    return seen


VOCAL_GENRE = {
    "name": "test_vocal",
    "music_prompt": "a soulful test beat",
    "bpm_range": [170, 175],
    "vocal_length_range_sec": [90, 120],
    "vocal": {"voice": "warm female vocal", "language": "en", "instrumental": False},
}


def test_titles_from_lyrics_file_reach_naming(tmp_path, monkeypatch, fake_acestep):
    monkeypatch.setenv("ALLOW_VOCALS", "1")
    lyric_file = tmp_path / "track1.txt"
    lyric_file.write_text(WITH_TITLES, encoding="utf-8")
    out_dir = tmp_path / "out"
    out_dir.mkdir()

    parsed = ace15.for_profile(VOCAL_GENRE, ace15.load_lyrics_file(str(lyric_file)))
    dst, *_ = ace15.generate_one(None, None, VOCAL_GENRE, parsed, out_dir, seed=4242)

    # 1. the engine sang the lyrics ONLY — no marker line, no title line
    assert "===" not in fake_acestep["lyrics"]
    assert "your side" not in fake_acestep["lyrics"]
    assert "i go to text you good morning" in fake_acestep["lyrics"]

    # 2. the sidecar landed beside the track and name_tracks reads it back
    assert dst.name == "test_vocal_4242.flac"
    cands = name_tracks._title_candidates(out_dir, "test_vocal", "4242")
    assert cands == ["your side", "good morning", "still yours"]

    # 3. naming uses the agent's title, not the vibe+seed fallback
    tracks = [("test_vocal", "4242", dst)]
    assert name_tracks._resolve_names(tracks, set(), [cands]) == ["your side"]


def test_plain_lyrics_file_still_writes_no_sidecar(tmp_path, monkeypatch, fake_acestep):
    monkeypatch.setenv("ALLOW_VOCALS", "1")
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    dst, *_ = ace15.generate_one(None, None, VOCAL_GENRE, ace15.parse_lyrics_text(PLAIN),
                                 out_dir, seed=7)
    assert list(out_dir.glob("*.lyrictitle")) == []
    assert name_tracks._title_candidates(out_dir, "test_vocal", "7") == []
    assert dst.exists()


def test_more_titles_than_tracks_and_fewer(tmp_path, monkeypatch):
    """One file's titles are shared by every track of a --lyrics-file run: extras are spare
    collision headroom; too few tracks fall back to the deterministic vibe+seed name."""
    monkeypatch.setattr(name_tracks, "GENRES", tmp_path)      # no real genre yaml -> vibe = profile
    cands = ["your side", "good morning", "still yours"]
    tracks = [("test_vocal", f"100{i}", tmp_path / f"t{i}.flac") for i in range(4)]

    # 3 candidates, 4 tracks: first three take distinct titles, the fourth falls back.
    names = name_tracks._resolve_names(tracks, set(), [cands] * 4)
    assert names[:3] == cands
    assert names[3] == "test-1003"                            # vibe first word + seed tail

    # 1 candidate, 2 tracks: the second can't reuse it -> fallback.
    names = name_tracks._resolve_names(tracks[:2], set(), [["your side"]] * 2)
    assert names == ["your side", "test-1001"]

    # candidate already in the registry -> next free one wins.
    assert name_tracks._resolve_names(tracks[:1], {"your side"}, [cands]) == ["good morning"]
