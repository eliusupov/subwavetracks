"""Emit DistroKid-ready lyric sheets for a mastered mix — one .txt per VOCAL track.

The distributor wants per-song lyrics, plain, no section tags, repeats written out.
This is a MANDATORY release step for any volume that has vocals.

How it stays correct without fragile bookkeeping (the filename tag lies — an early
"instrumental"-tagged take can be fully sung):
  1. VOCAL vs INSTRUMENTAL is measured from the AUDIO: demucs splits the vocal stem,
     we read its sustained energy (95th-pct frame RMS). Sung stems sit ~-20 dBFS,
     instrumentals ~-45 dBFS — a clean bimodal split, no filename guessing.
  2. For each vocal track we transcribe the stem (faster-whisper) and FUZZY-MATCH the
     transcript against every authored lyrics/*.txt, picking the best. The audio is the
     source of truth for WHICH lyric; the authored file is the source for the clean TEXT
     (whisper on sung-over-DnB is too garbled to ship).
  3. The matched lyric is cleaned to DistroKid's rules and written out.

Runs in .venv-baker (faster-whisper + numpy + soundfile); shells demucs in .venv-demucs.

Usage:
  D:/ai-music/.venv-baker/Scripts/python.exe src/music_channel/distrokid_lyrics.py \
      --tracklist output/<session>/tracklist --lyrics output/<session>/lyrics
  # writes:  output/<session>/lyrics for distrokid/NN Title.txt   (vocal tracks only)
  #          output/<session>/vocal_detect.json                   (per-file vocal bool)

Then run release_meta.py; it reads vocal_detect.json for accurate instrumental flags.
"""
import argparse
import glob
import json
import os
import re
import subprocess
import sys
import warnings
from pathlib import Path

warnings.filterwarnings("ignore")

DEMUCS_PY = r"D:\ai-music\.venv-demucs\Scripts\python.exe"
VOCAL_P95_DB = -34.0        # stem sustained-energy gate: above = sung (calibrated 2026-07-07)
MATCH_MIN = 0.35            # distinctive-word overlap floor for a confident lyric match
TAG_RE = re.compile(r"^\[.*\]$")
# stopwords stripped before matching so scores key on distinctive vocabulary, not "the/and/I"
STOP = set("the a an and or but so if then i you we he she it they me my your our his her "
           "to of in on at for with from by is am are was were be been being do did done "
           "not no yes just now here there this that these those all out up down off over "
           "as at into like when what who how why where than too very can could would should "
           "will not don didn im ive its".split())


# ---- DistroKid text cleaning -------------------------------------------------
def clean_lyric(text: str) -> str:
    """Strip section tags, capitalize each line, drop trailing punctuation,
    keep a single blank line between blocks. Repeats stay written out."""
    blocks, cur = [], []
    for raw in text.splitlines():
        s = raw.strip()
        if not s or TAG_RE.match(s):
            if cur:
                blocks.append(cur); cur = []
            continue
        s = s.rstrip(" .,;:!?-")
        if s:
            s = s[0].upper() + s[1:]
            cur.append(s)
    if cur:
        blocks.append(cur)
    return "\n\n".join("\n".join(b) for b in blocks) + "\n"


def distinctive_words(text: str) -> set[str]:
    """Set of distinctive (>2-char, non-stopword) words — the fuzzy-match key."""
    lines = [ln for ln in text.splitlines() if not TAG_RE.match(ln.strip())]
    toks = re.sub(r"[^a-z0-9 ]", " ", " ".join(lines).lower()).split()
    return {w for w in toks if len(w) > 2 and w not in STOP}


def overlap(transcript: set[str], lyric: set[str]) -> float:
    """Fraction of the authored lyric's distinctive words heard in the transcript.
    Robust to garbling + reordering + repeated choruses (set-based, length-independent)."""
    return len(transcript & lyric) / max(1, len(lyric))


# ---- vocal detection (demucs stem energy) ------------------------------------
def separate_vocals(files: list[Path], out_dir: Path) -> Path:
    stem_root = out_dir / "htdemucs"
    if not stem_root.is_dir():
        cmd = [DEMUCS_PY, "-m", "demucs", "--two-stems", "vocals",
               "-n", "htdemucs", "-o", str(out_dir), *map(str, files)]
        print(f"[distrokid] demucs on {len(files)} tracks ...", flush=True)
        subprocess.run(cmd, check=True)
    return stem_root


def stem_p95_db(stem: Path) -> float:
    import numpy as np, soundfile as sf
    y, sr = sf.read(str(stem))
    if y.ndim > 1:
        y = y.mean(axis=1)
    fr = int(0.2 * sr)
    frames = [20 * np.log10(np.sqrt(np.mean(y[i:i + fr] ** 2)) + 1e-12)
              for i in range(0, len(y) - fr, fr)]
    return float(np.percentile(frames, 95)) if frames else -120.0


# ---- main --------------------------------------------------------------------
def collect_tracks(folder: Path) -> list[Path]:
    out = []
    for p in sorted(folder.iterdir()):
        if p.suffix.lower() in (".wav", ".flac") and ".pre." not in p.name and "_BASELINE" not in p.name:
            out.append(p)
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--tracklist", required=True, help="folder of ordered mastered tracks")
    ap.add_argument("--lyrics", required=True, help="folder of authored lyric .txt files")
    ap.add_argument("--tmp", default=r"D:\ai-music\tmp\distrokid_stems",
                    help="scratch dir for demucs stems (D: only)")
    args = ap.parse_args()

    tl = Path(args.tracklist)
    tracks = collect_tracks(tl)
    if not tracks:
        sys.exit(f"[distrokid] no tracks in {tl}")
    lyric_files = {p: distinctive_words(p.read_text(encoding="utf-8"))
                   for p in sorted(Path(args.lyrics).glob("*.txt"))}

    out_dir = tl.parent / "lyrics for distrokid"
    out_dir.mkdir(exist_ok=True)

    stem_root = separate_vocals(tracks, Path(args.tmp))
    from faster_whisper import WhisperModel
    model = None  # lazy: only load if a vocal track exists

    detect, made = {}, 0
    for i, trk in enumerate(tracks, 1):
        stem = stem_root / trk.stem / "vocals.wav"
        p95 = stem_p95_db(stem)
        is_vocal = p95 > VOCAL_P95_DB
        detect[trk.name] = {"vocal": is_vocal, "p95_db": round(p95, 1)}
        if not is_vocal:
            print(f"INSTR | p95={p95:6.1f} | {trk.name}", flush=True)
            continue
        if model is None:
            model = WhisperModel("base", device="cuda", compute_type="float16")
        segs, _ = model.transcribe(str(stem), language="en", beam_size=5, vad_filter=False)
        transcript = distinctive_words(" ".join(s.text for s in segs))
        best, score = None, 0.0
        for lp, ln in lyric_files.items():
            r = overlap(transcript, ln)
            if r > score:
                best, score = lp, r
        title = re.sub(r"^\d+\s+", "", trk.stem)          # "01 boxes" -> "boxes"
        fn = f"{i:02d} {title.title()}.txt"
        if best and score >= MATCH_MIN:
            (out_dir / fn).write_text(clean_lyric(best.read_text(encoding="utf-8")), encoding="utf-8")
            detect[trk.name]["lyric"] = best.name
            made += 1
            print(f"VOCAL | p95={p95:6.1f} | {trk.name} -> {best.name} (match {score:.2f})", flush=True)
        else:
            print(f"VOCAL | p95={p95:6.1f} | {trk.name} -> NO CONFIDENT MATCH "
                  f"(best {score:.2f}) — add lyric by hand", flush=True)

    (tl.parent / "vocal_detect.json").write_text(json.dumps(detect, indent=2), encoding="utf-8")
    nv = sum(d["vocal"] for d in detect.values())
    print(f"\n[distrokid] {nv} vocal / {len(tracks) - nv} instrumental; "
          f"wrote {made} lyric sheets -> {out_dir}")


if __name__ == "__main__":
    main()
