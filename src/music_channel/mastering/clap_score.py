"""clap_score.py -- audio<->text perceptual judgement via CLAP (runs in .venv-baker).

CLAP embeds audio into a joint audio/text space, so we can ask "how much does this master sound
like <a human description>?" -- a learned, perceptual read that crude DSP can't give. We score
each candidate's cosine similarity to opposed descriptor pairs:

  smooth  vs  harsh         -> tonal ease (smoothness = smooth - harsh; higher is better)
  vocal_fwd vs vocal_buried -> vocal placement (clarity = vocal_fwd - vocal_buried)
  muddy                     -> low-end congestion (lower is better)

Optionally also reports similarity to loved REFERENCE tracks (Maduk/Flite) -- "does it sound like
the good reference." Reuses src/music_channel/clap_util.py (loads the music checkpoint once).

USAGE
  BPY=D:/ai-music/.venv-baker/Scripts/python.exe
  $BPY clap_score.py --cands a.wav b.wav ... [--refs ref1.wav ref2.wav] [--json]
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # src/music_channel/
import clap_util  # noqa: E402

DESCRIPTORS = {
    "smooth": "a smooth, warm, balanced, pleasant, easy-to-listen master",
    "harsh": "a harsh, fatiguing, brittle, piercing, overly bright and sibilant master",
    "vocal_fwd": "a clear, forward, intelligible lead vocal sitting on top of the music",
    "vocal_buried": "a muffled, distant, buried lead vocal lost underneath the music",
    "muddy": "a muddy, boomy, congested, cluttered, woolly low end",
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cands", nargs="+", required=True)
    ap.add_argument("--refs", nargs="*", default=[])
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    keys = list(DESCRIPTORS)
    desc_emb = clap_util.embed_text([DESCRIPTORS[k] for k in keys])   # (K, 512), L2-normed
    ref_emb = None
    if a.refs:
        ref_emb = clap_util._norm(np.stack([clap_util.embed_file_pooled(r) for r in a.refs]).mean(0))

    out = []
    for p in a.cands:
        emb = clap_util.embed_file_pooled(p)                 # (512,), L2-normed
        sims = emb @ desc_emb.T                              # cosine (both normed)
        d = {k: round(float(sims[i]), 4) for i, k in enumerate(keys)}
        rec = {
            "file": Path(p).name,
            "clap_smoothness": round(d["smooth"] - d["harsh"], 4),   # higher = smoother/less harsh
            "clap_vocal_clarity": round(d["vocal_fwd"] - d["vocal_buried"], 4),  # higher = vocal forward
            "clap_muddy": d["muddy"],                                # lower = cleaner lows
        }
        if ref_emb is not None:
            rec["clap_ref_sim"] = round(float(emb @ ref_emb), 4)
        out.append(rec)

    if a.json:
        print(json.dumps(out))
    else:
        for r in out:
            extra = f"  refsim {r['clap_ref_sim']}" if "clap_ref_sim" in r else ""
            print(f"{r['file']:36} smoothness {r['clap_smoothness']:+.3f}  "
                  f"vocal_clarity {r['clap_vocal_clarity']:+.3f}  muddy {r['clap_muddy']:.3f}{extra}")


if __name__ == "__main__":
    main()
