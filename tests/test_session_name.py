"""Smallest check that run_full_flow's session-folder naming holds (girl_vol<n>_genre vs timestamp)."""
import types

from music_channel.run_full_flow import _session_name, _slug


def _args(**kw):
    return types.SimpleNamespace(**{"character": None, "genre": None, "volume": 0, **kw})


def test_informative_name():
    assert _session_name(_args(character="Mira", genre="Vaporware", volume=1)) == "mira_vol1_vaporware"
    # spelling/punctuation in the genre is slugged, not literal
    assert _session_name(_args(character="Mira", genre="city pop!", volume=2)) == "mira_vol2_citypop"


def test_timestamp_fallback():
    # no character or no genre -> 14-digit YYYYmmdd_HHMMSS fallback (digits + one underscore)
    name = _session_name(_args(genre="vaporware", volume=1))
    assert name.replace("_", "").isdigit() and len(name) == 15, name


def test_slug():
    assert _slug("Liquid DnB") == "liquiddnb"


if __name__ == "__main__":
    test_informative_name()
    test_timestamp_fallback()
    test_slug()
    print("ok: session-name naming")
