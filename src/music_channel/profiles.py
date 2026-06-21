"""Shared genre-profile loading + prompt building (engine-agnostic).

Kept dependency-light (pyyaml + stdlib only) so it imports cleanly under every
engine venv — SA3 (`.venv`), ACE-Step 1.5 (`.venv-ace15`) and YuE (`.venv-yue`).
`music.py` (SA3), `ace15.py` and `yue.py` all build their prompts from here, so a
single `config/genres/*.yaml` profile drives all three engines.

- SA3 (instrumental) uses `build_prompt` (core prompt + BPM + sampled *_pool +
  variations).
- Vocal engines (ACE/YuE) use `build_caption` (the same prompt plus a sung-vocal
  descriptor) and source lyrics via `lyrics_llm` (see the engine scripts).
"""
import random
from pathlib import Path

import yaml

GENRE_DIR = Path(__file__).resolve().parents[2] / "config" / "genres"
# baked_* profiles live here, NOT in GENRE_DIR, so the orchestrator's default
# "every config/genres/*.yaml" run never picks them up until a human promotes
# a winner into config/genres. load_genre still resolves them by name so the
# baker (and an explicit --profile baked_x) can use them directly.
BAKED_DIR = Path(__file__).resolve().parents[2] / "profile_baker" / "baked_profiles"

# Default sung-vocal descriptor appended to a profile's prompt for vocal engines
# when the profile's `vocal:` block doesn't specify one.
DEFAULT_VOICE = "warm intimate female vocals, like a soft girlfriend"

# Let ACE infer the key from the music (empty string = auto-detect).
DEFAULT_KEYSCALE = ""


def load_genre(name: str) -> dict:
    """Load a genre, resolving `base:` inheritance and `prompt_add` merging.

    A fork sets `base: <name>` and only states its delta: `prompt_add` is
    appended to the base `music_prompt`; any other key overrides.
    """
    path = GENRE_DIR / f"{name}.yaml"
    if not path.exists():
        path = BAKED_DIR / f"{name}.yaml"
    with open(path, encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    parent_name = cfg.get("base")
    if not parent_name:
        return cfg
    parent = load_genre(parent_name)
    prompt_add = cfg.pop("prompt_add", None)
    merged = {**parent, **cfg}
    if prompt_add:
        merged["music_prompt"] = parent["music_prompt"] + ", " + prompt_add
    merged.pop("base", None)
    return merged


def build_prompt(genre: dict, rng: random.Random) -> str:
    """Core prompt + random BPM + per-run musical variation, to fight sameness.

    For every list-valued key named `*_pool` we sample ONE entry, so each run
    gets a different tonality, lead instrument and atmosphere. Then a random
    sample of `prompt_variations` layers on extra colour. Pools are inherited by
    forks like any other field.
    """
    parts = [genre["music_prompt"]]
    bpm_range = genre.get("bpm_range")
    if bpm_range:
        parts.append(f"{rng.randint(int(bpm_range[0]), int(bpm_range[1]))} bpm")
    for key, val in genre.items():
        # effects_pool is sampled separately (only *sometimes*), see pick_effects.
        if key == "effects_pool":
            continue
        if key.endswith("_pool") and isinstance(val, list) and val:
            parts.append(rng.choice(val))
    variations = genre.get("prompt_variations") or []
    if variations:
        parts += rng.sample(variations, k=min(2, len(variations)))
    parts += pick_effects(genre, rng)
    return ", ".join(parts)


def pick_effects(genre: dict, rng: random.Random, chance: float = 0.35) -> list[str]:
    """Sometimes pick 1-2 DnB production effects from the profile's `effects_pool`.

    Effects are a spice, not a constant: only ~1 in 3 runs gets any, and of those
    only ~15% get a second one (overbearing stacks made tracks sound gimmicky). We
    only NAME the effect and let the model infer where/how to place it.
    """
    effects = genre.get("effects_pool")
    if not effects or rng.random() >= chance:
        return []
    k = 2 if (len(effects) >= 2 and rng.random() < 0.15) else 1
    return rng.sample(effects, k)


def build_caption(genre: dict, rng: random.Random) -> str:
    """Concise, genre-strict caption for ACE-Step (a vocal engine).

    Deliberately SHORT. ACE follows a focused prompt far better than the rich,
    instrument-laden SA3 prompt — feeding it the full `build_prompt` pulled in
    off-genre instruments (sax, grand piano, strings) from the `lead_pool`. So we
    give it only the genre, tempo and a sparse-vocal hint, and let ACE supply the
    rest from the genre it already knows. (YuE builds its own tags in yue.py.)
    """
    style = genre.get("display_name", genre["name"]).lower()
    vocal = genre.get("vocal") or {}
    parts = [style]
    # Optional compact genre-character descriptor (profile `ace_style`). Kept short
    # and free of specific lead instruments on purpose: ACE follows a focused
    # caption far better than the rich SA3 prompt, so this only adds the genre's
    # core *quality* (soulful, atmospheric, jazzy) and lets ACE supply the rest.
    ace_style = genre.get("ace_style")
    if ace_style:
        parts.append(ace_style)
    bpm = pick_bpm(genre, rng)
    if bpm:
        parts.append(f"{bpm} bpm")
    bass_pool = genre.get("bass_pool")
    if bass_pool:
        # Unlike lead_pool, bass character is core to the genre rather than an
        # off-genre instrument risk, so it's safe to include in the short caption too.
        parts.append(rng.choice(bass_pool))
    if vocal.get("instrumental"):
        # No sung voice: appending a singer descriptor here fights the instrumental
        # flag and produces the unwanted high vocals.
        parts.append("instrumental, no vocals")
    else:
        parts.append("mostly instrumental")
        parts.append(vocal.get("voice", DEFAULT_VOICE))
    parts += pick_effects(genre, rng)   # variable DnB effects (stutter, chops, …)
    return ", ".join(parts)


def is_instrumental(genre: dict) -> bool:
    """True if the profile asks the vocal engines for no sung vocals."""
    return bool((genre.get("vocal") or {}).get("instrumental"))


def pick_bpm(genre: dict, rng: random.Random) -> int | None:
    bpm_range = genre.get("bpm_range")
    if not bpm_range:
        return None
    return rng.randint(int(bpm_range[0]), int(bpm_range[1]))


def pick_duration(genre: dict, rng: random.Random) -> int:
    lo, hi = genre.get("length_range_sec", [genre.get("target_length_sec", 180)] * 2)
    return rng.randint(int(lo), int(hi))


def vocal_keyscale(genre: dict) -> str:
    """The key to pin for ACE-Step (profile `vocal.keyscale` or a low-minor default)."""
    return (genre.get("vocal") or {}).get("keyscale", DEFAULT_KEYSCALE)


def vocal_guideline(genre: dict, rng: random.Random) -> str:
    """A mood/theme hint for the lyric LLM, sampled from the profile's metadata."""
    moods = genre.get("moods") or ["warm", "emotive", "nocturnal"]
    themes = genre.get("themes") or ["late night", "city lights", "longing"]
    return f"Mood: {rng.choice(moods)}. Theme: {rng.choice(themes)}."
