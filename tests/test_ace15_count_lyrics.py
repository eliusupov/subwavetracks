"""write_lyrics is LLM-free: per profile it returns count-length lyric sets —
[Instrumental] for instrumental/force_instrumental, fixed `vocal.lyrics` when set,
else FALLBACK_LYRICS (agent supplies real per-song vocals via --lyrics-file)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from music_channel import ace15


def test_write_lyrics_is_llm_free():
    ace15.is_instrumental = lambda g: g.get("instrumental", False)

    instr = {"instrumental": True}
    vocal_fixed = {"vocal": {"lyrics": "[Chorus]\nla la\n"}}
    vocal_none = {"vocal": {"voice": "x"}}

    out = ace15.write_lyrics(
        {"i": instr, "vf": vocal_fixed, "vn": vocal_none},
        {"i": 1, "vf": 1, "vn": 1}, count=3)
    assert out["i"] == ["[Instrumental]"] * 3            # instrumental token
    assert out["vf"] == ["[Chorus]\nla la\n"] * 3        # fixed profile lyrics
    assert out["vn"] == [ace15.FALLBACK_LYRICS] * 3      # no supply -> fallback

    out2 = ace15.write_lyrics({"vn": vocal_none}, {"vn": 1}, count=2, force_instrumental=True)
    assert out2["vn"] == ["[Instrumental]"] * 2          # force overrides vocal

    # the module no longer wires the dormant lyric LLM
    assert not hasattr(ace15, "lyrics_llm")


def test_parse_lyrics_files():
    # one path per track, order preserved, blanks dropped (count = len)
    assert ace15.parse_lyrics_files("a.txt,b.txt,c.txt") == ["a.txt", "b.txt", "c.txt"]
    assert ace15.parse_lyrics_files(" a.txt , b.txt ") == ["a.txt", "b.txt"]  # trims whitespace
    assert ace15.parse_lyrics_files("a.txt,,b.txt,") == ["a.txt", "b.txt"]   # drops empties
    assert ace15.parse_lyrics_files("only.txt") == ["only.txt"]
    assert ace15.parse_lyrics_files("") == []                                # empty -> SystemExit upstream


if __name__ == "__main__":
    test_write_lyrics_is_llm_free()
    test_parse_lyrics_files()
    print("OK: ace15 write_lyrics is LLM-free + parse_lyrics_files")
