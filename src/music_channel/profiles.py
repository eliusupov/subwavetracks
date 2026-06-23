"""Shared genre-profile loading + prompt building (engine-agnostic).

Kept dependency-light (pyyaml + stdlib only) so it imports cleanly under every
engine venv — SA3 (`.venv`) and ACE-Step 1.5 (`.venv-ace15`).
`music.py` (SA3) and `ace15.py` both build their prompts from here, so a
single `config/genres/*.yaml` profile drives both engines.

- SA3 (instrumental) uses `build_prompt` (core prompt + BPM + sampled *_pool +
  variations).
- ACE-Step 1.5 (vocals) uses `build_caption` (the same prompt plus a sung-vocal
  descriptor) and sources lyrics via `lyrics_llm` (see the engine scripts).
"""
import os
import random
from pathlib import Path

import yaml

GENRE_DIR = Path(__file__).resolve().parents[2] / "config" / "genres"
# baked_* profiles live here, NOT in GENRE_DIR, so the orchestrator's default
# "every config/genres/*.yaml" run never picks them up until a human promotes
# a winner into config/genres. load_genre still resolves them by name so the
# baker (and an explicit --profile baked_x) can use them directly.
BAKED_DIR = Path(__file__).resolve().parents[2] / "profile_baker" / "baked_profiles"

# INSTRUMENTAL-ONLY MODE (user, 2026-06-19): the channel no longer ships vocal tracks —
# ACE's sung vocals were never good enough ("vocals are still junk"). This hard-blocks sung
# vocals in code: `is_instrumental` is forced True for EVERY profile, so write_lyrics never
# loads the lyric LLM, generate_one always passes instrumental=True, and build_caption emits
# "instrumental, no vocals" (never a voice descriptor). The `vocal:` blocks in the profiles
# and DEFAULT_VOICE are left in place but inert. Flip this to False to re-enable the old
# vocal path. Generation is ace15-only now.
INSTRUMENTAL_ONLY = True

# Effects OFF by default (user, 2026-06-19: "no effects needed at all"). The effects_pool +
# pick_effects machinery is kept intact but inert — flip this to True (or set EFFECTS=1 in the
# env) to re-enable the sampled DnB production effects.
ENABLE_EFFECTS = False

# Default sung-vocal descriptor appended to a profile's prompt for vocal engines
# when the profile's `vocal:` block doesn't specify one. (Inert while INSTRUMENTAL_ONLY.)
DEFAULT_VOICE = "natural relaxed female vocal, breathy and emotive, live studio take"

# Pin the vocal key so ACE stops drifting high / into the wrong key (the original
# "" let ACE auto-detect, which is what caused the high/atonal vocal complaint).
DEFAULT_KEYSCALE = ""  # empty = ACE auto-detects; LoRA nudges toward liquid DnB harmony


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


def pick_effects(genre: dict, rng: random.Random, chance: float = 1.0) -> list[str]:
    """Pick DnB production effects from the profile's `effects_pool`.

    Tuned UP 2026-06-19 — tracks sounded boring/flat with the old sparse application
    ("~1 in 3 runs got a single effect"). Now effects apply on EVERY run (chance=1.0),
    2 by default and 3 about a third of the time. We only NAME the effect and let the
    model infer where/how to place it.
    """
    # Effects are OFF by default now (ENABLE_EFFECTS=False). Opt back in per-run with EFFECTS=1;
    # NO_EFFECTS=1 still force-disables (kept for back-compat). The default channel sound is
    # clean, no sampled production effects.
    if os.environ.get("NO_EFFECTS") == "1":
        return []
    if not ENABLE_EFFECTS and os.environ.get("EFFECTS") != "1":
        return []
    effects = genre.get("effects_pool")
    if not effects or rng.random() >= chance:
        return []
    k = 3 if (len(effects) >= 3 and rng.random() < 0.33) else 2
    return rng.sample(effects, min(k, len(effects)))


def build_caption(genre: dict, rng: random.Random) -> str:
    """Concise, genre-strict caption for ACE-Step (a vocal engine).

    Deliberately SHORT. ACE follows a focused prompt far better than the rich,
    instrument-laden SA3 prompt — feeding it the full `build_prompt` pulled in
    off-genre instruments (sax, grand piano, strings) from the `lead_pool`. So we
    give it only the genre, tempo and a sparse-vocal hint, and let ACE supply the
    rest from the genre it already knows.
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
    if is_instrumental(genre):
        # No sung voice: appending a singer descriptor here fights the instrumental
        # flag and produces the unwanted high vocals. INSTRUMENTAL_ONLY forces this
        # branch for every profile (the channel is instrumental-only now); the
        # ALLOW_VOCALS=1 escape hatch (see is_instrumental) flips it for vocal tests.
        parts.append("instrumental, no vocals")
    else:
        # A sung LEAD vocal — not a textural one. Do NOT say "mostly instrumental"
        # here: it directly contradicts the lyrics we feed in, and ACE-Step's own
        # docs warn that a caption fighting the lyrics confuses the model and
        # collapses the voice down into the instrumental bed — exactly the "vocals
        # are part of the music, not a vocal line" defect. Emphasize a clear,
        # up-front lead instead (gender comes from the profile `voice`/DEFAULT_VOICE).
        parts.append("with a clear lead vocal, vocals mixed up front and present")
        parts.append(vocal.get("voice", DEFAULT_VOICE))
    parts += pick_effects(genre, rng)   # variable DnB effects (stutter, chops, …)
    return ", ".join(parts)


def is_instrumental(genre: dict) -> bool:
    """True if the vocal engines should produce NO sung vocals. Forced True for every
    profile while INSTRUMENTAL_ONLY (the channel is instrumental-only now), regardless
    of the profile's `vocal:` block."""
    if INSTRUMENTAL_ONLY and os.environ.get("ALLOW_VOCALS") != "1":
        # ALLOW_VOCALS=1 is a per-run escape hatch for vocal experiments (the channel policy
        # stays instrumental-only); it lets is_instrumental fall through to the profile's flag.
        return True
    return bool((genre.get("vocal") or {}).get("instrumental"))


def pick_bpm(genre: dict, rng: random.Random) -> int | None:
    bpm_range = genre.get("bpm_range")
    if not bpm_range:
        return None
    return rng.randint(int(bpm_range[0]), int(bpm_range[1]))


def pick_duration(genre: dict, rng: random.Random, instrumental: bool = True) -> int:
    # Vocal takes use a shorter range (vocal_length_range_sec) so the lyric line
    # stays coherent; instrumental takes use length_range_sec. Vocal falls back to
    # the instrumental range if the profile doesn't set a vocal-specific one.
    default = genre.get("length_range_sec", [genre.get("target_length_sec", 180)] * 2)
    key = "length_range_sec" if instrumental else "vocal_length_range_sec"
    lo, hi = genre.get(key, default)
    return rng.randint(int(lo), int(hi))


def lora_for(genre: dict) -> tuple[str | None, float | None]:
    """Per-profile LoRA adapter (path, scale) from the optional `lora:` block.

    A genre yaml may carry::

        lora:
          path: 'D:\\ai-music\\lora\\<genre>\\final'
          scale: 0.35

    so each genre selects its OWN trained adapter (the channel is single-LoRA per
    ACE call, so all profiles in one run must share a genre/LoRA). Returns (None,
    None) when the profile sets nothing — the caller (`ace15.py`) then falls back
    to its channel-default `DEFAULT_LORA`/`DEFAULT_LORA_SCALE`. See the
    genre-initiator playbook.
    """
    lora = genre.get("lora") or {}
    return lora.get("path"), lora.get("scale")


def vocal_keyscale(genre: dict) -> str:
    """The key to pin for ACE-Step (profile `vocal.keyscale` or a low-minor default)."""
    return (genre.get("vocal") or {}).get("keyscale", DEFAULT_KEYSCALE)


def vocal_guideline(genre: dict, rng: random.Random) -> str:
    """A mood/theme hint for the lyric LLM, sampled from the profile's metadata."""
    moods = genre.get("moods") or ["warm", "emotive", "nocturnal"]
    themes = genre.get("themes") or ["late night", "city lights", "longing"]
    return f"Mood: {rng.choice(moods)}. Theme: {rng.choice(themes)}."
