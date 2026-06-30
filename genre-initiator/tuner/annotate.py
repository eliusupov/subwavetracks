"""Generic, spec-driven annotation -> dataset.json for the ACE-Step LoRA trainer.

Genre-parameterized port of `tuner/annotate.py`. Per sliced track: BPM + keyscale
(librosa via src/music_channel/features.py), a consistent style caption from the spec's
`base_style`, and lyrics. Writes `dataset/dataset.json` in the `{"metadata","samples"}`
format `train.py --preprocess --dataset-json` consumes.

LESSON (genre-specific BPM): DnB needed librosa half-time detections doubled; SLOW genres
(lofi/vaporwave ~70-90 bpm) must NOT be doubled — driven by the spec's `bpm_floor`
(0 = never double). LESSON (instrumental policy): `instrumental_only` skips Whisper entirely
and tags every track [Instrumental] — fast, and correct for instrumental genres.

    PY=D:/ai-music/.venv-baker/Scripts/python.exe
    $PY genre-initiator/tuner/annotate.py --spec genre-initiator/specs/<genre>.yaml
"""
import argparse
import json
import os
import sys
from pathlib import Path

# pin all model/data caches to D: (NEVER C:) BEFORE importing torch/whisper
os.environ.setdefault("HF_HOME", r"D:\ai-music\hf-cache")
os.environ.setdefault("HF_HUB_CACHE", r"D:\ai-music\hf-cache")

import yaml  # noqa: E402

try:                              # UTF-8 stdout (non-cp1252 track names) — see build_dataset.py
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

WHISPER_CACHE = r"D:\ai-music\whisper-models"
WHISPER_SIZE = "small"      # accuracy is secondary; small is fast + local

# make the shared librosa feature code importable (src/music_channel/features.py)
REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src" / "music_channel"))
import features as feat  # noqa: E402


def keyscale_str(key: str) -> str:
    parts = key.split()
    if len(parts) == 2:
        return f"{parts[0]} {parts[1].capitalize()}"
    return key


def forced_instrumental(stem: str, spec: dict) -> bool:
    """Explicitly-instrumental: whole-genre flag or a slug match. Everything else is
    DECIDED per-track by Whisper (auto vocal detection) — see main()."""
    if spec.get("instrumental_only"):
        return True
    return any(tok in stem for tok in (spec.get("instrumental_slugs") or []))


def track_number(stem: str) -> int | None:
    """Leading slice number of a dataset filename, e.g. '04_4_waterfront...' -> 4."""
    head = stem.split("_", 1)[0]
    return int(head) if head.isdigit() else None


def build_caption(spec: dict, bpm: int, key: str, instrumental: bool) -> str:
    voc = ", instrumental" if instrumental else ", emotive sung vocals"
    return f"{spec['base_style']}{voc}, around {bpm} bpm, {keyscale_str(key)}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--spec", required=True, help="path to the genre spec yaml")
    args = ap.parse_args()
    spec = yaml.safe_load(Path(args.spec).read_text(encoding="utf-8"))
    dataset = Path(spec["workspace"]) / "dataset"
    genre_label = spec.get("display_name", spec["genre"])
    bpm_floor = int(spec.get("bpm_floor", 0))
    # A transcription this long (chars) or more = a real vocal track; below = treat as
    # instrumental (Whisper hallucinates short fragments on instrumental music).
    vocal_min_chars = int(spec.get("vocal_min_chars", 25))
    # AUTHORITATIVE override: an explicit list of vocal slice numbers (the leading NN of the
    # dataset filenames). When set, ONLY these are vocal and Whisper auto-detect is bypassed
    # (Whisper still transcribes them for lyrics). Use when you know the tracklist by ear —
    # far more reliable than auto-detect on heavily-processed (slowed/chopped) vocals.
    vocal_tracks = spec.get("vocal_tracks")
    vocal_set = {int(n) for n in vocal_tracks} if vocal_tracks else None

    wavs = sorted([*dataset.glob("*.wav"), *dataset.glob("*.flac")])  # FLAC-everywhere
    if not wavs:
        sys.exit(f"no wav/flac in {dataset} — run build_dataset.py first")

    # Whisper is needed if any track can be vocal: explicit list, or auto-detect mode.
    need_whisper = vocal_set is not None or not spec.get("instrumental_only")
    mode = (f"explicit vocal_tracks={sorted(vocal_set)}" if vocal_set is not None
            else f"auto-vocal-detect (min {vocal_min_chars} chars)" if need_whisper
            else "instrumental-only")
    print(f"[annotate] {len(wavs)} tracks  bpm_floor={bpm_floor}  mode: {mode}")

    model = None
    if need_whisper:
        from faster_whisper import WhisperModel
        for dev, ct in (("cuda", "float16"), ("cpu", "int8")):
            try:
                print(f"[annotate] loading whisper '{WHISPER_SIZE}' on {dev} ...")
                model = WhisperModel(WHISPER_SIZE, device=dev, compute_type=ct,
                                     download_root=WHISPER_CACHE)
                break
            except Exception as exc:
                print(f"  {dev} failed: {exc}")
        if model is None:
            sys.exit("[annotate] could not load whisper on cuda or cpu")

    samples = []
    for w in wavs:
        y, sr = feat.load(str(w))
        f = feat.features(y, sr)
        bpm = int(round(f["bpm"]))
        if bpm_floor and bpm < bpm_floor:   # half-time fix (DnB); off for slow genres
            bpm *= 2
        key = f["key"]
        lang = spec.get("language", "en")

        if vocal_set is not None:
            # explicit list is authoritative; transcribe the named tracks for lyrics
            if track_number(w.stem) in vocal_set:
                segs, info = model.transcribe(str(w), beam_size=5)
                text = " ".join(s.text.strip() for s in segs).strip()
                instrumental, lyrics = False, (text or "[Instrumental]")
                lang = (getattr(info, "language", None) or lang)
            else:
                instrumental, lyrics = True, "[Instrumental]"
        elif forced_instrumental(w.stem, spec):
            instrumental, lyrics = True, "[Instrumental]"
        else:
            segs, info = model.transcribe(str(w), beam_size=5)
            text = " ".join(s.text.strip() for s in segs).strip()
            if len(text) >= vocal_min_chars:    # auto: real lyrics -> vocal track
                instrumental, lyrics = False, text
                lang = (getattr(info, "language", None) or lang)
            else:
                instrumental, lyrics = True, "[Instrumental]"
        print(f"  {w.name:44s} {bpm} bpm  {keyscale_str(key):10s} "
              f"{'INSTR' if instrumental else 'VOCAL'}  lyrics={len(lyrics)} chars")

        samples.append({
            "filename": w.name,
            "audio_path": w.name,
            "caption": build_caption(spec, bpm, key, instrumental),
            "lyrics": lyrics,
            "genre": genre_label,
            "bpm": bpm,
            "keyscale": keyscale_str(key),
            "timesignature": "4",
            "language": lang,
            "is_instrumental": instrumental,
            "duration": f["duration_sec"],
        })

    out = dataset / "dataset.json"
    out.write_text(json.dumps(
        {"metadata": {"tag_position": "prepend", "genre_ratio": 0, "custom_tag": ""},
         "samples": samples}, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\n[annotate] wrote {out} ({len(samples)} samples)")


if __name__ == "__main__":
    main()
