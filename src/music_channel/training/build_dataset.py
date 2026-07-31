"""Generic, spec-driven LoRA dataset builder for ANY genre.

Genre-parameterized (works for any genre's spec, not hardcoded to one genre). Reads a
genre spec (see src/music_channel/training/templates/genre_spec.template.yaml),
optionally downloads the reference mix, and slices the selected chapters into per-track
training WAVs under the spec's workspace `dataset/` dir (edge-trimming each boundary to
skip beatmatched crossfades).

    PY=D:/ai-music/.venv-baker/Scripts/python.exe
    $PY src/music_channel/training/build_dataset.py --spec src/music_channel/training/specs/<genre>.yaml --download
    $PY src/music_channel/training/build_dataset.py --spec ...                 --list
    $PY src/music_channel/training/build_dataset.py --spec ...                            # slice

Heavy audio lives on D: per the spec's `workspace` (never C:). See
`docs/NEW_GENRE_PLAYBOOK.md`. The next stage is annotate.py.
"""
import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import soundfile as sf
import yaml

# Windows cp1252 stdout crashes when printing non-cp1252 chapter titles (e.g. Japanese
# vaporwave track names) — the channel's documented gotcha (see remix.py). Reconfigure to UTF-8.
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

WINGET_LINKS = r"C:\Users\elius\AppData\Local\Microsoft\WinGet\Links"


def _ensure_ffmpeg_on_path() -> None:
    if Path(WINGET_LINKS, "ffmpeg.exe").exists():
        os.environ["PATH"] = WINGET_LINKS + os.pathsep + os.environ.get("PATH", "")


def load_spec(path: str) -> dict:
    spec = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    for req in ("genre", "workspace", "source_url"):
        if not spec.get(req):
            sys.exit(f"[build] spec missing required key: {req}")
    return spec


def download(spec: dict, ws: Path) -> None:
    """yt-dlp the reference mix to <workspace>/mix.wav + mix.info.json (kept for chapters)."""
    _ensure_ffmpeg_on_path()
    ws.mkdir(parents=True, exist_ok=True)
    wav = ws / "mix.wav"
    if wav.exists():
        print(f"[build] {wav} already present — skipping download")
        return
    cmd = [
        sys.executable, "-m", "yt_dlp", "-f", "bestaudio",
        "-x", "--audio-format", "wav", "--write-info-json", "--no-playlist",
        "-o", str(ws / "mix.%(ext)s"), spec["source_url"],
    ]
    print(f"[build] downloading {spec['source_url']} -> {wav}")
    proc = subprocess.run(cmd, text=True, encoding="utf-8", errors="replace")
    if proc.returncode != 0:
        sys.exit(f"[build] yt-dlp failed (exit {proc.returncode})")
    if not wav.exists():
        sys.exit(f"[build] expected {wav} but it is missing")


def _slug(text: str, idx: int) -> str:
    s = re.sub(r"[^a-zA-Z0-9]+", "_", text).strip("_").lower()[:48]
    return s or f"track_{idx:02d}"


def pick_window(mono, sr: int, window_sec: float, lead_frac: float = 0.45):
    """(start_sec, end_sec) of the most energetic sustained region of a mono track.

    Prog-techno songs run 6-12 min but preprocess front-truncates to the first ~240s
    (preprocess_audio.py: audio[:, :max_samples]) — losing the drop. So instead of the
    front, we hand the trainer ONE window centered on the energy peak (the drop). Because
    the drop is bracketed by its build (before) and breakdown (after), a ~150s window
    placed with the peak ~lead_frac in usually spans build->drop->breakdown in one clip.
    Short files (<= window) return whole.
    """
    import librosa
    import numpy as np
    dur = len(mono) / sr
    if dur <= window_sec:
        return 0.0, dur
    hop = 512
    rms = librosa.feature.rms(y=mono, hop_length=hop)[0]
    # smooth over ~12s so we find a sustained loud SECTION, not a single transient hit
    k = max(1, int((sr / hop) * 12))
    env = np.convolve(rms, np.ones(k) / k, mode="same")
    peak_t = int(np.argmax(env)) * hop / sr
    start = min(max(0.0, peak_t - lead_frac * window_sec), dur - window_sec)
    return start, start + window_sec


def pick_windows(mono, sr: int, window_sec: float, n: int = 1, lead_frac: float = 0.45):
    """Up to `n` energy-DISTINCT windows per track (list of (start,end) seconds).

    n=1 is exactly pick_window (the drop). n>=2 adds the QUIETEST sustained section
    (intro/breakdown/vocal verse), then a MID-energy one — so a style dataset sees the
    atmospheric + vocal parts of a song, not only its loudest drop. Energy-based selection
    self-separates loud vs quiet, so windows rarely overlap; a >=30s center gap is required
    for a pick to count as a distinct section (else it's dropped -> fewer windows on short/
    uniform tracks). Short files (<= window) return one whole-file window.
    """
    import librosa
    import numpy as np
    dur = len(mono) / sr
    peak = pick_window(mono, sr, window_sec, lead_frac)      # window 1 = the drop
    if n <= 1 or dur <= window_sec:
        return [peak]
    hop = 512
    rms = librosa.feature.rms(y=mono, hop_length=hop)[0]
    k = max(1, int((sr / hop) * 12))
    env = np.convolve(rms, np.ones(k) / k, mode="same")
    fps = sr / hop
    W = int(window_sec * fps)
    if len(env) <= W:
        return [peak]
    stride = max(1, int(fps))                                # ~1s candidate grid
    starts = list(range(0, len(env) - W + 1, stride))
    score = np.array([env[s:s + W].mean() for s in starts])
    order = [int(starts[int(np.argmin(score))])]            # quietest section
    if n >= 3:
        med = float(np.median(score))
        order.append(int(starts[int(np.argmin(np.abs(score - med)))]))
    chosen = [int(peak[0] * fps)]                            # peak start (frames)
    min_gap = int(fps * 30)                                  # >=30s apart = distinct section
    out = [peak]
    for cand in order:
        if len(out) >= n:
            break
        if all(abs(cand - c) >= min_gap for c in chosen):
            chosen.append(cand)
            s = min(max(0, cand), len(env) - W)
            out.append((s * hop / sr, (s + W) * hop / sr))
    return out


def build_local(audio_dirs: list[str], out_dir: str, window_sec: float,
                min_sec: float = 0.0, max_sec: float = float("inf"),
                windows_per_song: int = 1):
    """Local-folder mode: one energy-centered window per song (no URL/chapters/manual cues).

    Drop N full songs in one or more folders -> N training WAVs, fully automatic. Used
    instead of the URL+chapter path when the dataset is curated local files. Subfolders are
    scanned recursively. min_sec/max_sec skip fragments + continuous DJ megamixes (a label
    discography often bundles a 60-70 min "Album Mix" that's transition-contaminated).
    Next stage is annotate.py.
    """
    import librosa
    _ensure_ffmpeg_on_path()                       # mp3/m4a decode via ffmpeg backend
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("*.wav"):
        old.unlink()
    exts = {".wav", ".mp3", ".flac", ".ogg", ".opus", ".m4a"}
    files = sorted(p for d in audio_dirs for p in Path(d).rglob("*")
                   if p.suffix.lower() in exts)    # recurse all given folders
    if not files:
        sys.exit(f"[build] no audio files in {audio_dirs}")
    written, skipped = [], []
    for n, f in enumerate(files, 1):
        try:
            fdur = sf.info(str(f)).duration                 # header read, no full decode
        except Exception:
            fdur = librosa.get_duration(path=str(f))
        if fdur < min_sec or fdur > max_sec:                # fragment / megamix guard
            skipped.append(f.name)
            print(f"  SKIP {f.name}  ({fdur:.0f}s outside [{min_sec:.0f},{max_sec:.0f}]s)")
            continue
        y, sr = librosa.load(str(f), sr=None, mono=False)   # native sr, keep stereo
        mono = y if y.ndim == 1 else y.mean(axis=0)
        wins = pick_windows(mono, sr, window_sec, windows_per_song)
        for wi, (start, end) in enumerate(wins):
            clip = y[..., int(start * sr):int(end * sr)]
            data = clip.T if clip.ndim == 2 else clip        # soundfile wants (n, ch)
            tag = "" if len(wins) == 1 else f"_{wi}"          # _0 drop, _1 quiet, ...
            out_path = out / f"{n:02d}{tag}_{_slug(f.stem, n)}.wav"
            sf.write(str(out_path), data, sr)
            written.append(out_path.name)
            print(f"  {out_path.name:50s} {start:6.0f}-{end:6.0f}s  <- {f.name}")
    print(f"\n[build] wrote {len(written)} windows ({len(skipped)} skipped) -> {out}")
    return written


def load_chapters(ws: Path):
    info = json.loads((ws / "mix.info.json").read_text(encoding="utf-8"))
    ch = info.get("chapters") or []
    total = float(info.get("duration") or 0)
    for i, c in enumerate(ch):
        if i + 1 < len(ch) and not c.get("end_time"):
            c["end_time"] = ch[i + 1].get("start_time")
    return ch, total


def selection_indices(spec: dict, ch: list) -> list[int]:
    sel = spec.get("selection", "all")
    if sel == "all" or sel is None:
        return list(range(len(ch)))
    return [int(i) for i in sel]


def list_tracks(ws: Path, spec: dict):
    ch, total = load_chapters(ws)
    sel = set(selection_indices(spec, ch))
    print(f"mix: {total/60:.1f} min, {len(ch)} chapters  (selection: {len(sel)})\n")
    for i, c in enumerate(ch):
        s = c.get("start_time", 0)
        mark = " *" if i in sel else "  "
        print(f"{mark}{i:02d}  {int(s)//60:>3}:{int(s)%60:02d}  {c.get('title','')}")


def build(ws: Path, spec: dict):
    ch, total = load_chapters(ws)
    sel = selection_indices(spec, ch)
    edge = float(spec.get("edge_trim_sec", 5.0))
    min_slice = float(spec.get("min_slice_sec", 40.0))
    wav = ws / "mix.wav"
    sr = sf.info(str(wav)).samplerate
    out_dir = ws / "dataset"
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("*.wav"):
        old.unlink()

    written = []
    for n, idx in enumerate(sel, 1):
        c = ch[idx]
        start = float(c.get("start_time", 0))
        end = float(c.get("end_time") or total)
        s = start + edge
        e = end - edge
        dur = e - s
        title = c.get("title", "")
        if dur < min_slice:
            print(f"  [WARN] chapter {idx} '{title}' only {dur:.0f}s after trim")
        data, _ = sf.read(str(wav), start=int(s * sr), stop=int(e * sr))
        out = out_dir / f"{n:02d}_{_slug(title, idx)}.wav"
        sf.write(str(out), data, sr)
        written.append((out.name, title, dur))
        print(f"  {out.name:44s} {dur:5.0f}s  {title}")

    print(f"\n[build] wrote {len(written)} tracks -> {out_dir}")
    return written


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--spec", help="path to the genre spec yaml (URL/chapter mode)")
    ap.add_argument("--download", action="store_true", help="download the mix first")
    ap.add_argument("--list", action="store_true", help="print mix tracklist + selection")
    ap.add_argument("--audio-dir", nargs="+", help="LOCAL mode: one or more folders of full "
                    "songs -> one energy-centered window each (no spec/URL/manual cues needed)")
    ap.add_argument("--out", help="output dataset dir for --audio-dir mode (use <workspace>\\dataset)")
    ap.add_argument("--window-sec", type=float, default=150.0,
                    help="window length per song in --audio-dir mode (default 150; keep <=180 for 16GB)")
    ap.add_argument("--min-sec", type=float, default=0.0,
                    help="--audio-dir mode: skip songs shorter than this (fragments/interludes)")
    ap.add_argument("--max-sec", type=float, default=float("inf"),
                    help="--audio-dir mode: skip songs longer than this (continuous DJ megamixes)")
    ap.add_argument("--windows-per-song", type=int, default=1,
                    help="--audio-dir mode: energy-distinct windows per song (1=drop only; "
                    "2=drop+quiet section; 3=+mid). >1 gives a varied loud/quiet/vocal dataset")
    args = ap.parse_args()
    if args.audio_dir:                              # local-files path: no spec required
        if not args.out:
            sys.exit("[build] --audio-dir requires --out (the workspace dataset dir)")
        build_local(args.audio_dir, args.out, args.window_sec, args.min_sec, args.max_sec,
                    args.windows_per_song)
        sys.exit(0)
    if not args.spec:
        sys.exit("[build] need --spec (URL mode) or --audio-dir + --out (local mode)")
    spec = load_spec(args.spec)
    ws = Path(spec["workspace"])
    if args.download:
        download(spec, ws)
    if args.list:
        list_tracks(ws, spec)
    else:
        build(ws, spec)
