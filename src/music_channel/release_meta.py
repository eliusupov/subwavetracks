"""Generate music-store release metadata for a mix volume — the per-track manifest
Bandcamp + a distributor (DistroKid/Amuse) need, distinct from metadata.py's YouTube
video metadata.

Point it at a tracklist/ folder of ordered, mastered tracks ('NN title [tag].flac').
Emits, next to that folder:
  release.json  — machine-readable manifest (one day feeds an auto-uploader)
  release.txt   — human-readable, paste-into-the-upload-form sheet

What's derived vs fixed:
  title / track # / duration  — from the filename + ffprobe (reuses ffprobe_util.py helpers)
  genre                        — per VOLUME (--genre), mapped to store taxonomy; a mix is
                                 one genre, and curated tracklists carry stale profile tags
                                 that no longer resolve, so we DON'T look genre up per track
  instrumental vs vocal        — BEST-GUESS from the filename tag; marked EDIT in release.txt
                                 (no clean per-track signal in the pipeline yet — a human
                                 uploads manually and confirms)
  artist / songwriter / (P)    — fixed decisions (SUB WAVE TRACKS / your legal name / (P) 2026)

Usage:
  D:/ai-music/.venv/Scripts/python.exe src/music_channel/release_meta.py \
      --tracklist output/mira_vol1_dnb/tracklist --volume 1 --genre liquid_dnb \
      --character mira [--songwriter "Eli Yusupov"] [--album "Mira's Mix Vol 1"]
"""
import argparse
import json
import re
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from music_channel.ffprobe_util import _duration, _ffprobe, _fmt, _title

ARTIST = "SUB WAVE TRACKS"
LABEL = "SUB WAVE TRACKS"
DEFAULT_SONGWRITER = "Eli Usupov"  # passport Latin spelling; must match PRO/bank/tax

# our display_name / genre-arg substrings -> (store primary, store secondary)
STORE_GENRE = {
    "techno": ("Techno", "Electronic"),
    "citypop": ("Pop", "Electronic"),
    "city pop": ("Pop", "Electronic"),
    "mallsoft": ("Electronic", "Vaporwave"),
    "vaporwave": ("Electronic", "Vaporwave"),
    "dnb": ("Drum & Bass", "Electronic"),
    "drum": ("Drum & Bass", "Electronic"),
    "bass": ("Drum & Bass", "Electronic"),
}
# tokens in the '[profile_seed]' tag that imply a sung take (best-guess only)
VOCAL_HINT = re.compile(r"(vocal|voc|sing|male|female|chester|pendulum)", re.I)


def store_genre(genre: str) -> tuple[str, str]:
    g = genre.lower()
    for key, pair in STORE_GENRE.items():
        if key in g:
            return pair
    return ("Electronic", "")


def _tag(path: Path) -> str:
    m = re.search(r"\[(.+)\]\.(?:wav|flac)$", path.name)
    return m.group(1) if m else ""


def looks_vocal(path: Path) -> bool:
    return bool(VOCAL_HINT.search(_tag(path)))


def collect(folder: Path) -> list[Path]:
    """Ordered tracks, skipping obvious intermediates (*.pre.wav, *_BASELINE.*)."""
    out = []
    for p in sorted(folder.iterdir()):
        if p.suffix.lower() not in (".wav", ".flac"):
            continue
        if ".pre." in p.name or "_BASELINE" in p.name:
            continue
        out.append(p)
    return out


def build(folder: Path, volume: int, genre: str, songwriter: str,
          character: str | None, album: str | None) -> dict:
    year = datetime.now().year
    prim, sec = store_genre(genre)
    if not album:
        who = character.title() if character else prim
        album = f"{who}'s Mix Vol {volume}"
    # prefer measured vocal detection (distrokid_lyrics.py) over the filename guess
    detect_path = folder.parent / "vocal_detect.json"
    detect = json.loads(detect_path.read_text(encoding="utf-8")) if detect_path.exists() else {}
    ff = _ffprobe()
    tracks = []
    for i, p in enumerate(collect(folder), 1):
        d = detect.get(p.name)
        instrumental = (not d["vocal"]) if d else (not looks_vocal(p))
        t = {
            "track": i,
            "title": _title(p),
            "duration": _fmt(_duration(ff, p)),
            "instrumental": instrumental,   # measured if vocal_detect.json present, else filename guess
            "file": p.name,
        }
        if d and d.get("lyric"):
            t["lyric"] = f"lyrics/{d['lyric']}"
        tracks.append(t)
    return {
        "artist": ARTIST,
        "album": album,
        "volume": volume,
        "label": LABEL,
        "songwriter": songwriter,
        "copyright": f"℗ {year} {LABEL}",
        "genre_primary": prim,
        "genre_secondary": sec,
        "language": "English",
        "explicit": False,
        "isrc": "",   # distributor auto-assigns
        "upc": "",    # distributor auto-assigns
        "tracks": tracks,
    }


def render_txt(m: dict) -> str:
    L = [
        f"RELEASE: {m['album']}",
        f"Artist:      {m['artist']}",
        f"Label:       {m['label']}",
        f"Songwriter:  {m['songwriter']}   (must match your PRO registration)",
        f"Copyright:   {m['copyright']}",
        f"Genre:       {m['genre_primary']}" + (f" / {m['genre_secondary']}" if m['genre_secondary'] else ""),
        f"Language:    {m['language']}    Explicit: {'yes' if m['explicit'] else 'no'}",
        "ISRC/UPC:    auto-assigned by distributor",
        "",
        "AI-generated: DISCLOSE at the distributor when asked (streaming policy).",
        "",
        "TRACKS  (vocal/instr measured by distrokid_lyrics.py when vocal_detect.json"
        " is present, else a filename best-guess — verify):",
    ]
    for t in m["tracks"]:
        kind = "instrumental" if t["instrumental"] else "vocal"
        L.append(f"  {t['track']:>2}. {t['title']:<24} {t['duration']:>6}  [{kind}]")
    return "\n".join(L) + "\n"


def _selftest() -> None:
    assert store_genre("progressive_techno") == ("Techno", "Electronic")
    assert store_genre("liquid_dnb") == ("Drum & Bass", "Electronic")
    assert looks_vocal(Path("01 x [liquid_dnb_male_chester_1].wav")) is True
    assert looks_vocal(Path("05 y [liquid_dnb_1174475916].flac")) is False
    assert _title(Path("03 sunbeam [liquid_dnb_1].flac")) == "sunbeam"
    print("selftest ok")


def main() -> None:
    if "--selftest" in sys.argv:
        return _selftest()
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--tracklist", required=True, help="folder of ordered mastered tracks")
    ap.add_argument("--volume", type=int, required=True)
    ap.add_argument("--genre", required=True, help="volume genre (e.g. liquid_dnb, progressive_techno, citypop)")
    ap.add_argument("--songwriter", default=DEFAULT_SONGWRITER)
    ap.add_argument("--character", default=None, help="cover girl, for the default album title")
    ap.add_argument("--album", default=None, help="override album title")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args()

    folder = Path(args.tracklist)
    m = build(folder, args.volume, args.genre, args.songwriter, args.character, args.album)
    if not m["tracks"]:
        sys.exit(f"[release_meta] no tracks found in {folder}")
    (folder.parent / "release.json").write_text(json.dumps(m, indent=2), encoding="utf-8")
    (folder.parent / "release.txt").write_text(render_txt(m), encoding="utf-8")
    print(f"Wrote release.json + release.txt ({len(m['tracks'])} tracks) next to {folder}")


if __name__ == "__main__":
    main()
