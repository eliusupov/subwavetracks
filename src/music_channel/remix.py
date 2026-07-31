"""Make NEW, ORIGINAL DnB tracks — from a saved profile, or INSPIRED by input songs.

This is the baker's generation front-end for the channel. Two modes, same generator
(ACE-Step 1.5 text2music, fully original audio + freshly-written lyrics):

  - PROFILE-BASED  (`--profile <name>`): generate from a saved config/genres profile.
  - INPUT-BASED / "inspiration" (`--input <file>` / `--url <youtube>`): analyze the
    input's STYLE (bpm/key/mood/instrumentation/vocal character via librosa + CLAP) and
    generate an original DnB track in that style. **No source audio goes into the output**
    and lyrics are written fresh — so the result is a new composition, not a cover.

WHY inspiration, not cover (copyright): ACE's audio-to-audio `cover` task either ignores
the source (cover-noise <=0.05) or REPRODUCES its composition (cover-noise >=0.10, chroma
~0.85-0.95 vs a 0.54 "different-song" floor) — there is no safe middle, and any cover also
embeds the source audio that YouTube Content ID fingerprints. So covering copyrighted
tracks is takedown-bait; we use the input only as STYLE INSPIRATION instead. (The raw
`cover` task still exists in ace15.py for material you own/licensed.)

Multiple inputs/profiles are allowed (repeat the flag) — each gets its OWN batch.

GPU discipline: CLAP (analysis) is freed before generation; ace15 loads its own audio
model per call; mastering/scoring shell out to .venv. Quality-only gate (Audiobox).

    PY=D:/ai-music/.venv-baker/Scripts/python.exe
    $PY src/music_channel/remix.py --url "https://www.youtube.com/watch?v=XXXX" --tracks 3
    $PY src/music_channel/remix.py --input a.wav --input b.wav        # one batch each
    $PY src/music_channel/remix.py --profile liquid_dnb --tracks 4    # profile-based
"""
import argparse
import json
import os
import random
import re
import subprocess
import sys
from pathlib import Path

import clap_util
import download
import features as feat
import numpy as np
import soundfile as sf

# Interpreters (formerly profile_baker/engine_specs.py). PY_VENV is not an engine — it runs
# the .venv-side helpers (quality_gate.py); PY_ACE drives the ACE-Step engine itself.
PY_VENV = r"D:\ai-music\.venv\Scripts\python.exe"
PY_ACE = r"D:\ai-music\.venv-ace15\Scripts\python.exe"


def profile_name(base: str, engine: str) -> str:
    return f"baked_{base}_{engine}"


# Voice/negative knobs the inspired profile is built from (formerly profile_baker/
# profile_synth.py). DnB is a fixed-tempo genre, so the BPM range is hard-locked.
DNB_BPM_RANGE = [170, 175]
NEGATIVE = ("harsh, distorted, muddy, off-beat, noisy, clipping, thin weak bass, quiet, "
            "shrill piercing high vocals, falsetto, off-key vocals, harsh sibilance")
EFFECTY = {"reverse reverb swells", "chopped vocal samples", "vinyl crackle and warmth"}


def _voice_for(vocals: list) -> dict:
    """Pick a TUNED sung-voice block from the dominant CLAP vocal tag. All voices are
    warm + lower-register to avoid the shrill/high vocals ACE produced before."""
    top = vocals[0][0] if vocals else ""
    if "male" in top:
        return {"voice": "warm soulful male vocals, deep low-mid register, mellow and emotive",
                "language": "en"}
    if "female" in top:
        return {"voice": "warm soulful female vocals, deep low alto register, mellow and emotive, "
                         "no high notes or falsetto", "language": "en"}
    return {"voice": "soft warm female vocals in a deep low alto register, sparse wordless ooh "
                     "textures, mellow and dark, sitting low in the mix, no high notes",
            "language": "en"}

# Windows: force UTF-8 on our own stdout/stderr so re-printing an engine subprocess's output
# (which can contain non-cp1252 chars) never raises UnicodeEncodeError when stdout is
# redirected to a file (cp1252 by default). errors="replace" as a final belt-and-braces.
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

HERE = Path(__file__).resolve().parent
ROOT = HERE.resolve().parents[1]                 # repo root (src/music_channel -> repo)
# All remix workspace I/O lives on D: via the output/ junction (NVMe rule). The inspired
# profiles go to PROFILES, which profiles.load_genre resolves as its baked_* fallback dir.
WORK = ROOT / "output" / "remix"
BAKED_DIR = WORK / "profiles"
CAND = WORK / "candidates"
REPORTS = WORK / "reports"
INPUT_DIR = WORK / "inputs"
_WROTE = re.compile(r"Wrote (.+\.(?:wav|flac))\s*$")  # accept legacy wav + new flac

SILENCE_DB = -45.0
MIN_SRC_SEC = 20.0
DEFAULT_PROFILE = "liquid_dnb"
ANALYZE_SEC = 90.0   # a representative slice is plenty for style analysis
PQ_MIN = 6.5   # Production Quality floor -- this module's own quality-only pass/fail line
CE_MIN = 5.0   # Content Enjoyment floor (see quality())


def _run(cmd: list[str], env: dict | None = None) -> subprocess.CompletedProcess:
    proc = subprocess.Popen(cmd, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            text=True, encoding="utf-8", errors="replace", env=env)
    lines: list[str] = []
    for line in proc.stdout:
        line = line.rstrip("\n")
        print(line, flush=True)
        lines.append(line)
    proc.wait()
    return subprocess.CompletedProcess(cmd, proc.returncode or 0, "\n".join(lines), "")


def _wrote(stdout: str) -> list[Path]:
    return [Path(m.group(1).strip()) for m in (_WROTE.search(ln) for ln in stdout.splitlines()) if m]


# ---------------------------------------------------------------------------
# Input -> trimmed analysis slice (or None -> caller falls back to a profile)
# ---------------------------------------------------------------------------

def resolve_source(url: str | None, input_path: str | None, name: str) -> tuple[Path, Path] | None:
    """Returns (analysis_slice, full_source) or None.

    The analysis slice is trimmed to ANALYZE_SEC (plenty to fingerprint style). The full
    source is the WHOLE file — used as the cover-mode reference so cover tracks run the
    source song's full length instead of being cut to the 90s analysis slice.
    """
    raw: Path | None = None
    if url:
        try:
            INPUT_DIR.mkdir(parents=True, exist_ok=True)
            wav, _ = download.download(url, refs=INPUT_DIR / name)   # writes <dir>/mix.wav
            raw = wav
        except SystemExit as e:
            print(f"[remix] download failed ({e})")
            return None
    elif input_path:
        raw = Path(input_path)
        if not raw.exists():
            print(f"[remix] --input {raw} not found")
            return None
    if raw is None:
        return None

    try:
        y, sr = sf.read(str(raw))
    except Exception as e:
        print(f"[remix] cannot read source ({e})")
        return None
    y = y[: int(ANALYZE_SEC * sr)]
    peak = float(np.max(np.abs(y))) if y.size else 0.0
    dur = len(y) / sr if sr else 0.0
    if dur < MIN_SRC_SEC or 20 * np.log10(peak + 1e-9) < SILENCE_DB:
        print(f"[remix] source too short/silent (dur {dur:.1f}s)")
        return None
    INPUT_DIR.mkdir(parents=True, exist_ok=True)
    slice_path = INPUT_DIR / f"{name}_slice.flac"
    sf.write(str(slice_path), y, sr)
    print(f"[remix] analysis slice: {slice_path.name} ({dur:.1f}s); cover ref: full source")
    return slice_path, raw


# ---------------------------------------------------------------------------
# Analyze the input's style + synthesize an ace15 profile from it
# ---------------------------------------------------------------------------

def analyze_one(wav: Path) -> dict:
    """Minimal style fingerprint for ace15's profile (mood/texture/vocal + key)."""
    y, sr = feat.load(str(wav))
    f = feat.features(y, sr)
    emb = clap_util.embed_file_pooled(str(wav))
    tags = {}
    for cat, texts in clap_util.VOCAB.items():
        sims = clap_util.embed_text(texts) @ emb
        order = np.argsort(sims)[::-1]
        tags[cat] = [texts[i] for i in order[: (1 if cat == "vocals" else 4)]]
    return {
        "bpm_range": DNB_BPM_RANGE,
        "dominant_keys": [f["key"]],
        "lead_tags": tags["lead"],
        "mood_tags": tags["mood"],
        "texture_tags": tags["texture"],
        "vocals": [(tags["vocals"][0], 1)],
    }


def input_profile(name: str, agg: dict) -> str:
    """Write an ace15 profile derived from the input's analysis; return its name.

    Vocal (NOT instrumental) so ace15 writes COMPLETELY NEW lyrics and sings them.
    Reuses the tuned warm/low voice (`_voice_for`) + negative prompt. The style string is
    built from the input's CLAP mood/texture tags = the "inspired by this input" essence.
    """
    style = "drum and bass, rolling liquid breakbeats, " + ", ".join(agg["mood_tags"][:2])
    profile = {
        "name": profile_name(name, "ace15"),
        "display_name": style,
        "_baked_from": "remix inspiration (input style analysis)",
        "music_prompt": f"{style}, warm rounded sub bass, lush jazzy chords, spacious reverb",
        "negative_prompt": NEGATIVE,
        "bpm_range": DNB_BPM_RANGE,
        "vocal": _voice_for(agg["vocals"]),   # sings -> new lyrics
        "effects_pool": [t for t in agg["texture_tags"] if t in EFFECTY]
                        or ["reverse reverb swells", "chopped vocal samples"],
        "length_range_sec": [120, 210],
        "moods": ["Soulful", "Dreamy", "Uplifting", "Late Night", "Emotional"],
        "themes": ["Rainy City", "Midnight Drive", "Ocean Sunrise", "Neon Reflections"],
    }
    import yaml
    BAKED_DIR.mkdir(parents=True, exist_ok=True)
    out = BAKED_DIR / f"{profile['name']}.yaml"
    with open(out, "w", encoding="utf-8") as fh:
        yaml.safe_dump(profile, fh, sort_keys=False, allow_unicode=True, width=100)
    print(f"[remix] inspired profile {out.name}  style: {style}")
    return profile["name"]


def _free_clap() -> None:
    """Free CLAP from VRAM before ace15 generation needs the 16 GB."""
    import gc
    clap_util._MODEL = None
    gc.collect()
    try:
        import torch
        torch.cuda.empty_cache()
    except Exception:
        pass


# ---------------------------------------------------------------------------
# Generate (text2music, original) -> master -> quality-score
# ---------------------------------------------------------------------------

def generate(profile: str, seed: int, out_dir: Path, *,
             cover: Path | None = None, cover_strength: float = 0.7) -> list[Path]:
    cmd = [PY_ACE, "src/music_channel/ace15.py", profile,
           "--seed", str(seed), "--out-dir", str(out_dir)]
    if cover is not None:
        cmd += ["--cover", str(cover), "--cover-strength", str(cover_strength)]
    proc = _run(cmd)
    raws = _wrote(proc.stdout)
    if not raws:
        print(f"    [seed {seed}] FAILED: {proc.stderr[-200:].strip()}")
    return raws


def master(raw: Path) -> Path | None:
    """Mastering REMOVED (2026-06-19): keep the raw generator output untouched, just rename
    to the `_master.wav` name downstream naming/scoring expect (YouTube re-normalizes, and
    our master pass was over-processing the sound). The suffix is now a label, not a step."""
    out = raw.with_name(raw.stem + "_master.flac")
    raw.replace(out)
    return out


def quality(wav: Path) -> dict | None:
    """Score one take via quality_gate.py (single-file target -> a 1-take batch). Adapts its
    {genre, pq_floor, takes: [...]} shape to the {passed, PQ, CE, rank_score} fields this
    module's write_report()/run_batch() expect (quality_gate has no such per-take verdict --
    PASS/FAIL there is batch-relative -- so 'passed' here is our own PQ+CE floor check)."""
    # quality_gate.py uses package-relative imports (`from . import ...`), so it must run as
    # a module (-m), with src/ on PYTHONPATH -- a plain script path 401s on the relative import.
    env = {**os.environ, "PYTHONPATH": str(ROOT / "src")}
    proc = _run([PY_VENV, "-m", "music_channel.quality_gate", str(wav), "--json"], env=env)
    m = re.search(r"\{.*\}", proc.stdout, re.S)
    try:
        res = json.loads(m.group()) if m else None
    except json.JSONDecodeError:
        res = None
    if not res or not res.get("takes"):
        return None
    t = res["takes"][0]
    passed = (not t["veto"]) and t["PQ"] >= PQ_MIN and t["CE"] >= CE_MIN
    return {"file": t["file"], "passed": passed, "PQ": t["PQ"], "CE": t["CE"],
            "CU": t["CU"], "PC": t["PC"], "rank_score": round(t["PQ"] + t["CE"], 3)}


def write_report(name: str, mode: str, results: list[dict]) -> None:
    REPORTS.mkdir(parents=True, exist_ok=True)
    ranked = sorted(results, key=lambda r: -r["score"]["rank_score"])
    (REPORTS / f"{name}.json").write_text(
        json.dumps({"name": name, "mode": mode, "takes": ranked}, indent=2), encoding="utf-8")
    lines = [f"# {name}", "", f"mode: **{mode}** (original composition + new lyrics). "
             f"gate = quality-only (Audiobox PQ>=6.5 / CE>=5.0), ranked by PQ+CE.", "",
             "| take | pass | PQ+CE | PQ | CE |", "|------|------|-------|----|----|"]
    for r in ranked:
        s = r["score"]
        lines.append(f"| {r['file'][:34]} | {'PASS' if s['passed'] else 'fail'} | "
                     f"{s['rank_score']} | {s['PQ']} | {s['CE']} |")
    (REPORTS / f"{name}.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"[remix] wrote {REPORTS / f'{name}.md'}")


# ---------------------------------------------------------------------------

def run_batch(name: str, profile: str, mode: str, tracks: int, *,
             cover_src: Path | None = None, cover_strength: float = 0.7) -> None:
    out_dir = CAND / name
    out_dir.mkdir(parents=True, exist_ok=True)
    print(f"\n=== {name} :: {mode} :: profile {profile} :: {tracks} track(s) ===")
    takes: list[dict] = []
    for _ in range(tracks):
        seed = random.randint(1, 2**31 - 1)
        for raw in generate(profile, seed, out_dir, cover=cover_src, cover_strength=cover_strength):
            m = master(raw)
            if m:
                takes.append({"file": m.name, "path": str(m), "seed": seed})
    if not takes:
        print(f"[remix] {name}: nothing generated.")
        return
    for t in takes:
        s = quality(Path(t["path"]))
        t["score"] = s or {"passed": False, "PQ": 0, "CE": 0, "rank_score": -1.0}
    passers = sum(t["score"]["passed"] for t in takes)
    write_report(name, mode, takes)
    print(f"[remix] {name}: {passers}/{len(takes)} passed; "
          f"best {max(takes, key=lambda t: t['score']['rank_score'])['file']}")


def main() -> None:
    ap = argparse.ArgumentParser(description="Generate original DnB tracks from a profile or inspired by inputs.")
    ap.add_argument("--url", action="append", default=None, help="YouTube/yt-dlp URL (repeatable = one batch each)")
    ap.add_argument("--input", action="append", default=None, help="local source audio (repeatable)")
    ap.add_argument("--profile", action="append", default=None, help="saved config/genres profile (repeatable)")
    ap.add_argument("--tracks", type=int, default=3, help="tracks per input/profile")
    ap.add_argument("--fallback-profile", default=DEFAULT_PROFILE, help="profile used if an input can't be analyzed")
    ap.add_argument("--cover-strength", type=float, default=None,
                    help="if set, pass the source audio to ACE as cover reference with this strength (0–1)")
    args = ap.parse_args()

    if not (args.url or args.input or args.profile):
        sys.exit("give at least one --url, --input, or --profile")

    # PROFILE-BASED batches.
    for prof in args.profile or []:
        run_batch(prof, prof, "profile-based", args.tracks)

    # INPUT-BASED (inspiration) batches — analyze all first (CLAP), free it, then generate.
    inputs = [("url", u) for u in (args.url or [])] + [("file", f) for f in (args.input or [])]
    plans: list[tuple[str, str, Path | None]] = []   # (batch_name, profile_name, full_source)
    for kind, ref in inputs:
        name = re.sub(r"\W+", "_", Path(ref).stem if kind == "file" else ref)[-24:].strip("_") or "input"
        resolved = resolve_source(ref if kind == "url" else None,
                                  ref if kind == "file" else None, name)
        if resolved is None:
            print(f"[remix] {name}: not enough input -> falling back to profile '{args.fallback_profile}'")
            plans.append((name, args.fallback_profile, None))
        else:
            slice_path, full_src = resolved   # analyze the slice; cover off the full source
            plans.append((name, input_profile(name, analyze_one(slice_path)), full_src))
    if inputs:
        _free_clap()
    for name, prof, full_src in plans:
        mode = "profile fallback" if prof == args.fallback_profile else "input-based (inspiration)"
        cover_src = full_src if args.cover_strength is not None else None
        run_batch(name, prof, mode, args.tracks,
                  cover_src=cover_src, cover_strength=args.cover_strength or 0.7)


if __name__ == "__main__":
    main()
