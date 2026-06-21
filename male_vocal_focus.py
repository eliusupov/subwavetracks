"""Focused male-vocal LoRA sweep — 60 takes, OLD vs NEW lyric structure.

Zoom into the usable-for-DnB LoRA window (scale > ~0.43 is unfit, user 2026-06-21):
scales 0.39 / 0.40 / 0.41 only. Two profiles (chester, pendulum). 5 base hooks per
profile, each rendered in BOTH lyric structures at ALL 3 scales:

  5 hooks x 2 profiles x 3 scales x 2 structures = 60 takes
  (per profile per scale = 5 old + 5 new = 10)

The seed is FIXED per (profile, hook) across scales AND structures, so each hook is
"the same song" in all 6 of its renders — clean A/B for both scale and structure.

OLD structure (sparse, original):
  [inst] [verse] v1 [inst] [chorus] c [inst]
NEW structure (= original + 4 bars: new 2nd verse + bridge, chorus reprised):
  [inst] [verse] v1 [inst] [verse] v2 [chorus] c [inst] [bridge] b [chorus] c [inst]

No LLM is touched (lyrics baked in below). ACE loads ONCE with the liquid-DnB LoRA;
the scale is switched in-place (set_lora_scale).

  PYTHONUTF8=1 D:/ai-music/.venv-ace15/Scripts/python.exe male_vocal_focus.py
"""
import argparse
import os
import random
import sys
from pathlib import Path

os.environ["ALLOW_VOCALS"] = "1"   # render sung vocals despite INSTRUMENTAL_ONLY

REPO = Path(__file__).resolve().parent
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "src"))

from music_channel import ace15
from music_channel.profiles import load_genre, is_instrumental

SCALES = [0.39, 0.40, 0.41]
PROFILES = ["liquid_dnb_male_chester", "liquid_dnb_male_pendulum"]
HOOKS = 5   # base hooks per profile


def old_lyric(v1a, v1b, c1, c2):
    return f"[inst]\n[verse]\n{v1a}\n{v1b}\n[inst]\n[chorus]\n{c1}\n{c2}\n[inst]\n"


def new_lyric(v1a, v1b, c1, c2, v2a, v2b, b1, b2):
    return (f"[inst]\n[verse]\n{v1a}\n{v1b}\n[inst]\n[verse]\n{v2a}\n{v2b}\n"
            f"[chorus]\n{c1}\n{c2}\n[inst]\n[bridge]\n{b1}\n{b2}\n"
            f"[chorus]\n{c1}\n{c2}\n[inst]\n")


# (v1a, v1b, c1, c2) base + (v2a, v2b, b1, b2) the +4 bars. 5 hooks per profile.
CHESTER = [
    (("Quiet in the wreckage I remain", "Every swallowed word turns to flame",
      "I'm breaking out of the silence", "Screaming till the dark answers back"),
     ("Holding embers I can't put down", "Cold rooms swallow every sound",
      "Tear the walls and let me feel", "Everything I buried was real")),
    (("Numb hands reach for a pulse", "Cold rooms where the feeling died",
      "Don't let me go numb again", "Pull me back from the edge"),
     ("Hollow echo in my chest", "Reaching for the warmth I lost",
      "Wake me up before I drift", "Drag me back into the light")),
    (("Standing still behind the glass", "Watching selves I couldn't save",
      "Tear these walls down let me breathe", "I am more than my scars"),
     ("Every face I used to wear", "Cracked and falling to the floor",
      "I am not the glass tonight", "I will not break again")),
    (("Static hums beneath my skin", "Holding a light through the night",
      "Hold the line don't let go", "Morning always finds the broken"),
     ("Flicker fading in my hands", "Cupping light against the wind",
      "Carry me to morning's edge", "Hold me till the dark gives in")),
    (("Every promise cracked and bled", "Carried the weight til I fell",
      "Burn it down and start again", "I won't go quiet tonight"),
     ("Ashes of the man I built", "Scattered on the bedroom floor",
      "From the embers something new", "Rising stronger than before")),
]

PENDULUM = [
    (("Engine roaring through the night", "Neon bleeding down the lane",
      "We are the sound that won't fall", "Riding lightning into dawn"),
     ("Tires screaming on the turn", "Sky on fire behind us now",
      "Push it harder through the dark", "We were never meant to stop")),
    (("Bass drops like a falling sky", "City lights become a blur",
      "Turn it up and let it ride", "Anthem for the restless ones"),
     ("Streetlights melting into gold", "Speed dissolving all the noise",
      "Hands up high into the storm", "Let the bassline take control")),
    (("Speakers shaking through the dark", "Heartbeat locked into the break",
      "Rise up rise up never fall", "Stadium of stars tonight"),
     ("Walls are shaking with the sound", "Floor alive beneath our feet",
      "Higher higher take us up", "Til the ceiling starts to break")),
    (("Static charge across my skin", "Pulse alive beneath the strobe",
      "We were built to burn this bright", "Crash the night and never stop"),
     ("Lightning crawling up my spine", "Every nerve alive tonight",
      "Burn it down and start again", "We are louder than the dark")),
    (("Highway swallowing the dawn", "Headlights cut the falling rain",
      "Faster than the world can hold", "Breaking through the speed of sound"),
     ("Rain becomes a silver blur", "World dissolving in the speed",
      "Faster than the breaking day", "Outrun every fading light")),
]

POOLS = {"liquid_dnb_male_chester": CHESTER, "liquid_dnb_male_pendulum": PENDULUM}


def build(structure, profile, i):
    base, ext = POOLS[profile][i]
    return old_lyric(*base) if structure == "old" else new_lyric(*base, *ext)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-root", default="output/male_vocal_sweep/focus")
    ap.add_argument("--seed", type=int, default=20260621)
    ap.add_argument("--scales", default=None,
                    help="comma list of LoRA scales (default 0.39,0.40,0.41). Seeds are "
                         "seed-derived (not scale-derived), so a follow-up batch at other "
                         "scales reuses the SAME per-hook seeds + lyrics for a clean A/B.")
    args = ap.parse_args()
    scales = ([round(float(x), 2) for x in args.scales.split(",")]
              if args.scales else SCALES)

    out_root = Path(args.out_root)
    lyr_dir = out_root / "_lyrics"
    lyr_dir.mkdir(parents=True, exist_ok=True)

    genres = {}
    for p in PROFILES:
        g = load_genre(p)
        assert not is_instrumental(g), f"{p}: vocals not enabled (ALLOW_VOCALS missing?)"
        assert len(POOLS[p]) >= HOOKS, f"{p}: need {HOOKS} hooks"
        genres[p] = g

    # One fixed seed per (profile, hook) — reused across every scale and structure.
    rng = random.Random(args.seed)
    seed_map = {(p, i): rng.randint(0, 2**31 - 1) for p in PROFILES for i in range(HOOKS)}

    total = len(PROFILES) * len(scales) * HOOKS * 2  # *2 structures
    print(f"[focus] profiles={PROFILES} scales={scales} hooks={HOOKS} "
          f"structures=[old,new] TOTAL={total}", flush=True)

    # Persist all lyrics for the record.
    for structure in ("old", "new"):
        for p in PROFILES:
            for i in range(HOOKS):
                (lyr_dir / f"{structure}_{p}_h{i}.txt").write_text(
                    build(structure, p, i), encoding="utf-8")

    print(f"[focus] loading ACE + DnB LoRA ({ace15.DEFAULT_LORA}) @ {scales[0]}", flush=True)
    dit, llm = ace15.init_models(lora_path=ace15.DEFAULT_LORA, lora_scale=scales[0])
    done = 0
    cur_scale = None
    for structure in ("old", "new"):
        for prof in PROFILES:
            for scale in scales:
                if scale != cur_scale:
                    print(f"[focus] set_lora_scale({scale}): {dit.set_lora_scale(scale)}",
                          flush=True)
                    cur_scale = scale
                tag = f"s{scale:.2f}".replace(".", "p")
                out_dir = out_root / structure / prof / tag
                out_dir.mkdir(parents=True, exist_ok=True)
                for i in range(HOOKS):
                    seed = seed_map[(prof, i)]
                    done += 1
                    print(f"[focus] [{done}/{total}] {structure} {prof} {tag} h{i} seed={seed}",
                          flush=True)
                    dst = ace15.generate_one(dit, llm, genres[prof], build(structure, prof, i),
                                             out_dir, seed)
                    print(f"Wrote {dst}", flush=True)

    print(f"[focus] DONE -> {out_root}", flush=True)


if __name__ == "__main__":
    main()
