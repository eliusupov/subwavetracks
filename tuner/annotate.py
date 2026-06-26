"""Annotate the sliced training tracks -> dataset.json for the ACE-Step trainer.

Per track: BPM + keyscale (librosa, reusing src/music_channel/features.py), a consistent
liquid-DnB style caption, and lyrics — transcribed with faster-whisper for the vocal
tracks, "[Instrumental]" for the rest. Writes `dataset/dataset.json` in the format
`train.py --preprocess --dataset-json` consumes (a {"metadata", "samples":[...]} dict).

Generation is ace15-only and the model decides vocals vs. instrumental, so the dataset
deliberately mixes both modes. Lyric *accuracy* is secondary (we teach vocal register /
pitch / key + the instrumental mode), so a small Whisper model is fine.

    PY=D:/ai-music/.venv-baker/Scripts/python.exe
    $PY tuner/annotate.py
"""
import json
import os
import sys
from pathlib import Path

# pin all model/data caches to D: (never C:) BEFORE importing torch/whisper
os.environ.setdefault("HF_HOME", r"D:\ai-music\hf-cache")
os.environ.setdefault("HF_HUB_CACHE", r"D:\ai-music\hf-cache")

WORKSPACE = Path(r"D:\ai-music\tuner-workspace")
DATASET = WORKSPACE / "dataset"
WHISPER_CACHE = r"D:\ai-music\whisper-models"
WHISPER_SIZE = "small"      # accuracy is secondary; small is fast + local

# make the shared librosa feature code importable (src/music_channel/features.py)
REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src" / "music_channel"))
import features as feat  # noqa: E402

# Instrumental tracks (by slug substring) — everything else is treated as vocal.
INSTRUMENTAL = [
    "sub_focus", "kallisto", "radiance", "flite_kairos",
    "krooked_loa", "glxy", "logistics", "silence_groove", "rain_fall",
]

BASE_STYLE = ("melodic liquid drum and bass, atmospheric and soulful, "
              "rolling breakbeats, warm sub bass, lush pads")


def is_instrumental(stem: str) -> bool:
    return any(tok in stem for tok in INSTRUMENTAL)


def keyscale_str(key: str) -> str:
    # features returns e.g. "F minor" -> ACE wants "F Minor"
    parts = key.split()
    if len(parts) == 2:
        return f"{parts[0]} {parts[1].capitalize()}"
    return key


def build_caption(bpm: int, key: str, instrumental: bool) -> str:
    voc = ", instrumental" if instrumental else ", emotive sung vocals"
    return f"{BASE_STYLE}{voc}, around {bpm} bpm, {keyscale_str(key)}"


def main():
    wavs = sorted(DATASET.glob("*.wav"))
    if not wavs:
        sys.exit(f"no wavs in {DATASET} — run build_dataset.py first")

    vocal_wavs = [w for w in wavs if not is_instrumental(w.stem)]
    print(f"[annotate] {len(wavs)} tracks ({len(vocal_wavs)} vocal, "
          f"{len(wavs)-len(vocal_wavs)} instrumental)")

    # load whisper once (for the vocal tracks)
    model = None
    if vocal_wavs:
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
        instrumental = is_instrumental(w.stem)
        y, sr = feat.load(str(w))
        f = feat.features(y, sr)
        bpm = int(round(f["bpm"]))
        # liquid DnB is ~170-176; halve-time detections double back up
        if bpm < 120:
            bpm *= 2
        key = f["key"]
        lang = "en"

        if instrumental:
            lyrics = "[Instrumental]"
        else:
            segs, info = model.transcribe(str(w), beam_size=5)
            text = " ".join(s.text.strip() for s in segs).strip()
            lang = (getattr(info, "language", None) or "en")
            lyrics = text if text else "[Instrumental]"
        print(f"  {w.name:42s} {bpm} bpm  {keyscale_str(key):10s} "
              f"{'INSTR' if instrumental else 'VOCAL'}  lyrics={len(lyrics)} chars")

        samples.append({
            "filename": w.name,
            "audio_path": w.name,
            "caption": build_caption(bpm, key, instrumental),
            "lyrics": lyrics,
            "genre": "liquid drum and bass",
            "bpm": bpm,
            "keyscale": keyscale_str(key),
            "timesignature": "4",
            "language": lang,
            "is_instrumental": instrumental,
            "duration": f["duration_sec"],
        })

    out = DATASET / "dataset.json"
    out.write_text(json.dumps(
        {"metadata": {"tag_position": "prepend", "genre_ratio": 0, "custom_tag": ""},
         "samples": samples}, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\n[annotate] wrote {out} ({len(samples)} samples)")


if __name__ == "__main__":
    main()
