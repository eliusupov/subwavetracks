"""Analyze every slice in refs/tracks/ -> refs/analysis.json.

Per track: librosa features (BPM/key/structure/anti-boring inputs) + a pooled CLAP
embedding + top zero-shot tags per VOCAB category. Then aggregate across all tracks
into the reference fingerprint that drives profile synthesis AND scoring:
  - centroid embedding + the in-reference track->centroid similarity distribution
    (calibrates the genre-fit PASS threshold in score.py),
  - BPM range, dominant keys, and dominant lead/mood/texture/vocal tags.
"""
import argparse
import json
from collections import Counter
from pathlib import Path

import numpy as np

import clap_util
import features as feat

HERE = Path(__file__).resolve().parent
REFS = HERE / "refs"
TOPK = 3


def _tag_scores(audio_emb: np.ndarray, vocab_emb: dict) -> dict:
    """Top-k tags per category by cosine sim (audio & text are pre-normalized)."""
    out = {}
    for cat, (texts, embs) in vocab_emb.items():
        sims = embs @ audio_emb
        order = np.argsort(sims)[::-1]
        k = 1 if cat == "vocals" else TOPK
        out[cat] = [{"tag": texts[i], "sim": round(float(sims[i]), 3)} for i in order[:k]]
    return out


def analyze(refs: Path = REFS, only: str | None = None, out: Path | None = None) -> dict:
    tracks = sorted((refs / "tracks").glob("*.wav"))
    if only:
        # comma-separated substrings: keep a track if it matches ANY of them
        wants = [s.strip().lower() for s in only.split(",") if s.strip()]
        tracks = [t for t in tracks if any(w in t.name.lower() for w in wants)]
    if not tracks:
        raise SystemExit(f"[analyze] no slices in refs/tracks{f' matching {only!r}' if only else ''} "
                         "— run segment.py first")
    out = out or (refs / "analysis.json")

    # Pre-embed the vocabulary once.
    vocab_emb = {cat: (texts, clap_util.embed_text(texts))
                 for cat, texts in clap_util.VOCAB.items()}

    per_track, embeddings = [], []
    for i, wav in enumerate(tracks, 1):
        y, sr = feat.load(str(wav))
        f = feat.features(y, sr)
        emb = clap_util.embed_file_pooled(str(wav))
        embeddings.append(emb)
        tags = _tag_scores(emb, vocab_emb)
        per_track.append({"file": wav.name, "title": wav.stem[3:], **f, "tags": tags})
        print(f"  [{i}/{len(tracks)}] {wav.name}: {f['bpm']} bpm, {f['key']}, "
              f"lead={tags['lead'][0]['tag']}")

    emb_mat = np.stack(embeddings)
    centroid = emb_mat.mean(axis=0)
    centroid /= np.linalg.norm(centroid) + 1e-9
    sims = emb_mat @ centroid

    def _top_tags(cat: str, n: int) -> list[str]:
        c = Counter()
        for t in per_track:
            for d in t["tags"][cat]:
                c[d["tag"]] += 1
        return [tag for tag, _ in c.most_common(n)]

    bpms = np.array([t["bpm"] for t in per_track])
    # liquid mixes hover ~170-175; ignore half/double-time detection outliers for the range
    core = bpms[(bpms > 150) & (bpms < 185)]
    bpm_lo, bpm_hi = (int(np.percentile(core, 10)), int(np.percentile(core, 90))) if core.size else (172, 176)

    aggregate = {
        "n_tracks": len(per_track),
        "centroid": centroid.tolist(),
        "ref_self_similarity": {
            "min": round(float(sims.min()), 3),
            "p10": round(float(np.percentile(sims, 10)), 3),
            "mean": round(float(sims.mean()), 3),
        },
        "bpm_range": [bpm_lo, bpm_hi],
        "dominant_keys": [k for k, _ in Counter(t["key"] for t in per_track).most_common(5)],
        "lead_tags": _top_tags("lead", 6),
        "mood_tags": _top_tags("mood", 6),
        "texture_tags": _top_tags("texture", 6),
        "vocals": Counter(t["tags"]["vocals"][0]["tag"] for t in per_track).most_common(),
        # anti-boring reference percentiles -> score.py floors
        "variety_ref": {
            "dynamic_range_db_p25": round(float(np.percentile([t["dynamic_range_db"] for t in per_track], 25)), 2),
            "spectral_movement_p25": round(float(np.percentile([t["spectral_movement"] for t in per_track], 25)), 1),
            "onset_density_p25": round(float(np.percentile([t["onset_density_hz"] for t in per_track], 25)), 2),
            "segments_median": int(np.median([t["segments"] for t in per_track])),
            "repetition_p75": round(float(np.percentile([t["repetition"] for t in per_track], 75)), 3),
        },
    }

    result = {"tracks": per_track, "aggregate": aggregate}
    out.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(f"[analyze] {len(per_track)} tracks; bpm {bpm_lo}-{bpm_hi}; "
          f"genre-fit threshold (p10 self-sim) = {aggregate['ref_self_similarity']['p10']}")
    print(f"[analyze] leads={aggregate['lead_tags'][:3]} moods={aggregate['mood_tags'][:3]}")
    print(f"[analyze] wrote {out}")
    return result


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="analyze refs/tracks/*.wav")
    ap.add_argument("--only", default=None,
                    help="only analyze slices matching this substring (comma-separated = any)")
    ap.add_argument("--out", default=None, help="output analysis json path (default refs/analysis.json)")
    args = ap.parse_args()
    analyze(only=args.only, out=Path(args.out) if args.out else None)
