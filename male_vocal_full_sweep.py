"""FULL male-vocal LoRA sweep with FRESH per-track lyrics.

Phase 1 (LLM): generate a UNIQUE full male-vocal lyric for every track (custom
vocal-forward prompt — prominent Chester Bennington / Rob Swire delivery, NOT the
channel's sparse instrumental-led default), then unload the LLM.
Phase 2 (ACE): load ACE-Step 1.5 ONCE; for each profile x LoRA scale (set in-place
via set_lora_scale, no reload) render the tracks with random seeds + their own lyrics.

Lyrics first, audio second, so the LLM and the DiT never share the 16 GB card.

  PYTHONUTF8=1 D:/ai-music/.venv-ace15/Scripts/python.exe male_vocal_full_sweep.py \
      --profile liquid_dnb_male_chester --profile liquid_dnb_male_pendulum \
      --scale-min 0.40 --scale-max 0.50 --tracks 2 \
      --out-root output/male_vocal_sweep/full
"""
import argparse
import json
import os
import random
import sys
import urllib.error
import urllib.request
from pathlib import Path

os.environ["ALLOW_VOCALS"] = "1"   # render sung vocals despite INSTRUMENTAL_ONLY

REPO = Path(__file__).resolve().parent
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "src"))

from music_channel import ace15, lyrics_llm
from music_channel.profiles import (
    load_genre, is_instrumental, vocal_guideline, pick_bpm,
)

LYRIC_MODEL = lyrics_llm.DEFAULT_MODEL  # mythos-nano = the project default everywhere

THEMES = [
    "clawing back from the edge of giving up",
    "the silence after everyone leaves",
    "burning down the version of me that lied",
    "screaming so the numbness finally breaks",
    "holding a fading light through the longest night",
    "the weight of every promise I couldn't keep",
    "rising out of the wreckage stronger than before",
    "drowning in my own head and fighting for air",
    "the ghost of who I was won't let me sleep",
    "tearing through the walls to feel alive again",
    "one more sunrise on the far side of the pain",
    "the war between the man I am and the man I fear",
    "letting go of a hand that was never really there",
    "carrying the scars like armor into the dark",
    "shouting at a sky that never answers back",
    "the moment everything cracked and the light got in",
    "running from a shadow that wears my own face",
    "the fragile hope that morning always comes",
    "breaking the cycle that nearly broke me",
    "still standing when the storm swore I would fall",
    "the echo of a goodbye I never got to say",
    "finding a pulse where there was only cold",
]

SYS_VOCAL = (
    "You are a lyricist for emotive, anthemic drum and bass songs with PROMINENT "
    "male lead vocals in the style of Chester Bennington (Linkin Park) and Rob Swire "
    "(Pendulum) — raw, cathartic, powerful, dynamic. Write a FULL song with clear sung "
    "sections that build from intimate verses to a soaring chorus. Output ONLY the "
    "lyrics using the section tags [verse], [chorus], [bridge] on their own lines, "
    "2 to 4 lines per section, vivid and singable. No title, no commentary, no markdown."
)

FALLBACK = (
    "[verse]\nCaught between the silence and the scream\nEvery broken promise in between\n"
    "[chorus]\nI won't go down, I won't go quiet\nBurning through the dark to find the light\n"
    "[verse]\nEvery scar a map of where I've been\nTearing down the walls to breathe again\n"
    "[bridge]\nLet it break, let it burn away\nI am still alive, I will not fade\n"
    "[chorus]\nI won't go down, I won't go quiet\nBurning through the dark to find the light\n"
)


def gen_vocal_lyric(theme: str, seed: int) -> str:
    user = (
        f"Write original lyrics for an emotive male-vocal liquid drum and bass song "
        f"(~174 BPM). Theme: {theme}. Structure: [verse] [chorus] [verse] [bridge] "
        f"[chorus]. Make it distinct, heartfelt and powerful."
    )
    body = {
        "model": LYRIC_MODEL, "temperature": 1.05, "max_tokens": 4096,
        "messages": [{"role": "system", "content": SYS_VOCAL},
                     {"role": "user", "content": user}],
        "seed": int(seed),
    }
    req = urllib.request.Request(
        f"{lyrics_llm.BASE_URL}/chat/completions",
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=180) as resp:
            data = json.load(resp)
        text = lyrics_llm._clean(data["choices"][0]["message"]["content"].strip())
    except (urllib.error.URLError, KeyError, TimeoutError, json.JSONDecodeError) as e:
        print(f"[fullsweep] lyric LLM failed ({e}) -> fallback", flush=True)
        return FALLBACK
    return text or FALLBACK


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--profile", action="append", required=True)
    ap.add_argument("--scales", default=None,
                    help="explicit comma list of LoRA scales (overrides min/max/step)")
    ap.add_argument("--scale-min", type=float, default=None)
    ap.add_argument("--scale-max", type=float, default=None)
    ap.add_argument("--scale-step", type=float, default=0.01)
    ap.add_argument("--tracks", type=int, default=2)
    ap.add_argument("--out-root", required=True)
    ap.add_argument("--lyric-seed", type=int, default=20260621)
    ap.add_argument("--lyric-mode", choices=["vocal", "regular"], default="regular",
                    help="'regular' = the project's standard lyrics_llm.generate_lyrics "
                         "(qwopus, profile moods/themes); 'vocal' = custom Chester-forward prompt")
    args = ap.parse_args()

    if args.scales:
        scales = [round(float(x), 2) for x in args.scales.split(",")]
    else:
        step_c = round(args.scale_step * 100)
        scales = [c / 100 for c in range(round(args.scale_min * 100),
                                         round(args.scale_max * 100) + 1, step_c)]
    out_root = Path(args.out_root)
    lyr_dir = out_root / "_lyrics"
    lyr_dir.mkdir(parents=True, exist_ok=True)

    genres = {}
    for p in args.profile:
        g = load_genre(p)
        assert not is_instrumental(g), f"{p}: vocals not enabled (ALLOW_VOCALS missing?)"
        genres[p] = g

    # Build the full slot list: (profile, scale, track_index). Each gets a UNIQUE lyric.
    slots = [(prof, scale, t)
             for prof in args.profile for scale in scales for t in range(args.tracks)]
    total = len(slots)
    print(f"[fullsweep] profiles={args.profile} scales={scales} tracks={args.tracks} "
          f"TOTAL={total}", flush=True)

    # ---- Phase 1: fresh lyrics per track (LLM up, then down) -------------------
    model = lyrics_llm.DEFAULT_MODEL   # mythos-nano for both lyric modes (project default)
    print(f"[fullsweep] PHASE 1 ({args.lyric_mode}): generating {total} lyric sets "
          f"({model})", flush=True)
    rng = random.Random(args.lyric_seed)
    lyrics = []
    lyrics_llm.load_model(model)
    try:
        for i, (prof, scale, t) in enumerate(slots):
            lseed = rng.randint(0, 2**31 - 1)
            if args.lyric_mode == "vocal":
                label = THEMES[rng.randrange(len(THEMES))]
                text = gen_vocal_lyric(label, lseed)
            else:
                # Regular flow: the project's standard lyric path (sparse, instrumental-led,
                # themed from the profile's moods/themes), exactly as ace15.write_lyrics does.
                g = genres[prof]
                label = vocal_guideline(g, random.Random(lseed))
                text = lyrics_llm.generate_lyrics(
                    label, bpm=pick_bpm(g, random.Random(lseed)),
                    seed=lseed, model=model) or FALLBACK
            tag = f"s{scale:.2f}".replace(".", "p")
            (lyr_dir / f"{prof}_{tag}_t{t}.txt").write_text(text, encoding="utf-8")
            lyrics.append(text)
            print(f"[fullsweep] lyric [{i+1}/{total}] {prof} {tag} t{t} :: {label}",
                  flush=True)
    finally:
        lyrics_llm.unload_model(model)

    # ---- Phase 2: audio (ACE loaded once; scale switched in-place) -------------
    print(f"[fullsweep] PHASE 2: rendering {total} takes", flush=True)
    dit, llm = ace15.init_models(lora_path=ace15.DEFAULT_LORA, lora_scale=scales[0])
    done = 0
    cur_scale = None
    for (prof, scale, t), lyric in zip(slots, lyrics):
        if scale != cur_scale:
            print(f"[fullsweep] set_lora_scale({scale}): {dit.set_lora_scale(scale)}",
                  flush=True)
            cur_scale = scale
        tag = f"s{scale:.2f}".replace(".", "p")
        out_dir = out_root / prof / tag
        out_dir.mkdir(parents=True, exist_ok=True)
        seed = random.randint(0, 2**31 - 1)
        done += 1
        print(f"[fullsweep] [{done}/{total}] {prof} {tag} t{t} seed={seed}", flush=True)
        dst = ace15.generate_one(dit, llm, genres[prof], lyric, out_dir, seed)
        print(f"Wrote {dst}", flush=True)

    print(f"[fullsweep] DONE -> {out_root}", flush=True)


if __name__ == "__main__":
    main()
