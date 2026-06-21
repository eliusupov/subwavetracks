"""One LoRA-scale 'run' of the male-vocal sweep: load ACE-Step 1.5 ONCE, render N
songs (each its own seed + pre-written lyric file) for a male-vocal profile, at a
fixed --lora-scale. Lyrics are fixed (no lyric LLM) so the ONLY variable across the
sweep is the LoRA scale; vocals are forced on via ALLOW_VOCALS=1.

  D:/ai-music/.venv-ace15/Scripts/python.exe male_vocal_sweep.py \
      --profile liquid_dnb_male_chester --lora-scale 0.38 \
      --out-dir output/male_vocal_sweep/chester_s0p38 \
      --song 111:output/male_vocal_sweep/lyrics/01_breaking.txt \
      --song 222:output/male_vocal_sweep/lyrics/02_numb_again.txt \
      --song 333:output/male_vocal_sweep/lyrics/03_hold_on.txt
"""
import argparse
import os
import sys
from pathlib import Path

os.environ["ALLOW_VOCALS"] = "1"   # escape hatch: render sung vocals despite INSTRUMENTAL_ONLY

REPO = Path(__file__).resolve().parent
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "src"))

from music_channel import ace15
from music_channel.profiles import load_genre, is_instrumental


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--profile", required=True)
    ap.add_argument("--lora-scale", type=float, required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--song", action="append", required=True,
                    help="seed:lyrics_file (repeatable)")
    args = ap.parse_args()

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    genre = load_genre(args.profile)
    assert not is_instrumental(genre), "vocals not enabled — ALLOW_VOCALS missing?"

    songs = []
    for s in args.song:
        seed_str, lyr = s.split(":", 1)
        songs.append((int(seed_str), Path(lyr).read_text(encoding="utf-8")))

    print(f"[sweep] profile={args.profile} lora_scale={args.lora_scale} songs={len(songs)}",
          flush=True)
    dit, llm = ace15.init_models(lora_path=ace15.DEFAULT_LORA, lora_scale=args.lora_scale)

    for i, (seed, lyrics) in enumerate(songs, 1):
        print(f"[sweep] === song {i}/{len(songs)} seed={seed} ===", flush=True)
        dst = ace15.generate_one(dit, llm, genre, lyrics, out_dir, seed)
        print(f"Wrote {dst}", flush=True)

    print(f"[sweep] DONE profile={args.profile} lora_scale={args.lora_scale} "
          f"-> {out_dir}", flush=True)


if __name__ == "__main__":
    main()
