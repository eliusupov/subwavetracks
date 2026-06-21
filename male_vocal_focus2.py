"""Fine-grained male-vocal LoRA micro-sweep — NEW structure, FRESH lyrics.

Zooms into LoRA 0.401-0.405 (0.001 steps) on the two male profiles, NEW (+4-bar)
lyric structure only, with 2 brand-new hooks per profile (distinct from the focus run's
5). Each hook rendered at all 5 scales with a FIXED per-hook seed, so 0.401 vs 0.405
differ only by scale. Uses the default liquid_dnb LoRA (the Pendulum LoRA isn't trained
yet). 2 profiles x 2 hooks x 5 scales = 20 takes.

  PYTHONUTF8=1 D:/ai-music/.venv-ace15/Scripts/python.exe male_vocal_focus2.py
"""
import os
import random
import sys
from pathlib import Path

os.environ["ALLOW_VOCALS"] = "1"

REPO = Path(__file__).resolve().parent
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "src"))

from music_channel import ace15
from music_channel.profiles import load_genre, is_instrumental

SCALES = [0.401, 0.402, 0.403, 0.404, 0.405]
PROFILES = ["liquid_dnb_male_chester", "liquid_dnb_male_pendulum"]
OUT_ROOT = Path("output/male_vocal_sweep/focus2")
SEED = 20260621


def new_lyric(v1a, v1b, c1, c2, v2a, v2b, b1, b2):
    return (f"[inst]\n[verse]\n{v1a}\n{v1b}\n[inst]\n[verse]\n{v2a}\n{v2b}\n"
            f"[chorus]\n{c1}\n{c2}\n[inst]\n[bridge]\n{b1}\n{b2}\n"
            f"[chorus]\n{c1}\n{c2}\n[inst]\n")


# 2 FRESH hooks per profile (base v1/chorus + ext v2/bridge). New, not from the focus run.
CHESTER = [
    (("Voices in the static call my name", "Every quiet hour feels the same",
      "I am screaming underneath the calm", "Tear me open let me feel alive"),
     ("Hollowed out and running on the fumes", "Chasing light through all this broken glass",
      "Break the silence let it bleed", "I am more than what they buried")),
    (("Down here where the shadows learn my face", "Every fall has carved me into stone",
      "I will rise out of the ashes now", "Burning brighter than the dark I knew"),
     ("Cracked but I am still standing tall", "Every scar a story I survived",
      "Let the old me burn away", "I am born again tonight")),
]

PENDULUM = [
    (("Engine screaming through the pouring rain", "Neon ghosts are racing in the glass",
      "We are lightning tearing up the night", "Nothing left to lose so hold on tight"),
     ("Faster than the fear that's on our backs", "Burning every bridge we leave behind",
      "Push it til the morning breaks", "We were born to never stop")),
    (("Sirens howling in the broken dark", "Concrete trembling underneath the bass",
      "Rise up roaring like a tidal wave", "We will not go quiet in the storm"),
     ("Wired and alive beneath the strobe", "Every heartbeat hammering the floor",
      "Let it shake the world awake", "We are thunder breaking free")),
]

POOLS = {"liquid_dnb_male_chester": CHESTER, "liquid_dnb_male_pendulum": PENDULUM}


def main() -> None:
    lyr_dir = OUT_ROOT / "_lyrics"
    lyr_dir.mkdir(parents=True, exist_ok=True)

    genres = {}
    for p in PROFILES:
        g = load_genre(p)
        assert not is_instrumental(g), f"{p}: vocals not enabled (ALLOW_VOCALS missing?)"
        genres[p] = g

    rng = random.Random(SEED)
    seed_map = {(p, i): rng.randint(0, 2**31 - 1) for p in PROFILES for i in range(2)}

    total = len(PROFILES) * 2 * len(SCALES)
    print(f"[focus2] profiles={PROFILES} scales={SCALES} hooks=2 TOTAL={total}", flush=True)

    for p in PROFILES:
        for i in range(2):
            (lyr_dir / f"{p}_h{i}.txt").write_text(
                new_lyric(*POOLS[p][i][0], *POOLS[p][i][1]), encoding="utf-8")

    print(f"[focus2] loading ACE + DnB LoRA ({ace15.DEFAULT_LORA}) @ {SCALES[0]}", flush=True)
    dit, llm = ace15.init_models(lora_path=ace15.DEFAULT_LORA, lora_scale=SCALES[0])
    done = 0
    cur_scale = None
    for prof in PROFILES:
        for scale in SCALES:
            if scale != cur_scale:
                print(f"[focus2] set_lora_scale({scale}): {dit.set_lora_scale(scale)}", flush=True)
                cur_scale = scale
            tag = f"s{scale:.3f}".replace(".", "p")
            out_dir = OUT_ROOT / prof / tag
            out_dir.mkdir(parents=True, exist_ok=True)
            for i in range(2):
                lyr = new_lyric(*POOLS[prof][i][0], *POOLS[prof][i][1])
                seed = seed_map[(prof, i)]
                done += 1
                print(f"[focus2] [{done}/{total}] {prof} {tag} h{i} seed={seed}", flush=True)
                dst = ace15.generate_one(dit, llm, genres[prof], lyr, out_dir, seed)
                print(f"Wrote {dst}", flush=True)

    print(f"[focus2] DONE -> {OUT_ROOT}", flush=True)


if __name__ == "__main__":
    main()
