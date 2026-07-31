"""Shared genre-profile loading + prompt building (engine-agnostic).

Kept dependency-light (pyyaml + stdlib only) so it imports cleanly under every
engine venv — SA3 (`.venv`) and ACE-Step 1.5 (`.venv-ace15`).
`music.py` (SA3) and `ace15.py` both build their prompts from here, so a
single `config/genres/*.yaml` profile drives both engines.

- SA3 (instrumental) uses `build_prompt` (core prompt + BPM + sampled *_pool +
  variations).
- ACE-Step 1.5 (vocals) uses `build_caption` (the same prompt plus a sung-vocal
  descriptor) and sources lyrics from the agent's `--lyrics-file` (see the engine scripts).
"""
import os
import random
import re
from pathlib import Path

import yaml

GENRE_DIR = Path(__file__).resolve().parents[2] / "config" / "genres"
# remix.py writes its runtime-derived `baked_*` inspiration profiles here (on D: via the
# output/ junction), OUT of GENRE_DIR so the orchestrator's default "every
# config/genres/*.yaml" run never picks them up. load_genre still resolves them by name
# so remix's generated profile (and an explicit --profile baked_x) can be used directly.
BAKED_DIR = Path(__file__).resolve().parents[2] / "output" / "remix" / "profiles"


def default_profiles() -> list[str]:
    """Profile stems the orchestrator runs when no --profile is given: every config/genres/*.yaml
    EXCEPT any flagged `disabled: true`. A disabled profile stays on disk and is still runnable via an
    explicit --profile (load_genre resolves it by name) — it's just benched out of the default flow
    (e.g. its LoRA renders bad music, pending a fix)."""
    out = []
    for p in sorted(GENRE_DIR.glob("*.yaml")):
        try:
            cfg = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
        except Exception:
            cfg = {}
        if not cfg.get("disabled"):
            out.append(p.stem)
    return out

# INSTRUMENTAL-ONLY MODE (user, 2026-06-19): the channel no longer ships vocal tracks —
# ACE's sung vocals were never good enough ("vocals are still junk"). This hard-blocks sung
# vocals in code: `is_instrumental` is forced True for EVERY profile, so write_lyrics returns
# the [Instrumental] token, generate_one always passes instrumental=True, and build_caption emits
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
DEFAULT_VOICE = "natural relaxed female vocal, breathy and emotive"

# Pin the vocal key so ACE stops drifting high / into the wrong key (the original
# "" let ACE auto-detect, which is what caused the high/atonal vocal complaint).
DEFAULT_KEYSCALE = ""  # empty = ACE auto-detects; LoRA nudges toward liquid DnB harmony

# ONE shared negative for every genre (user 2026-07-01): a few pure music-quality tags, NO
# genre/style-fencing words (those fought the LoRA/prompt and made trash). load_genre forces this
# for all genres — per-yaml negative_prompt/negative_add are ignored. Edit here, nowhere else.
NEGATIVE_PROMPT = "distorted, low quality"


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
        cfg["negative_prompt"] = NEGATIVE_PROMPT   # single source; ignore any per-yaml value
        return cfg
    parent = load_genre(parent_name)
    prompt_add = cfg.pop("prompt_add", None)
    cfg.pop("negative_add", None)                   # style-fencing negatives dropped (see NEGATIVE_PROMPT)
    merged = {**parent, **cfg}
    if prompt_add:
        merged["music_prompt"] = parent["music_prompt"] + ", " + prompt_add
    merged["negative_prompt"] = NEGATIVE_PROMPT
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
        # music_prompt_pool is a full-caption pool for the ACE build_caption path, NOT an
        # additive fragment — never append it onto SA3's build_prompt caption.
        if key in ("effects_pool", "music_prompt_pool"):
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


def build_caption(genre: dict, rng: random.Random, style_override: str | None = None,
                  voice_override: str | None = None) -> str:
    """Caption for ACE-Step (a vocal engine). Two wirings, chosen by `ace_style`:

    * SINGLE-PROMPT (no `ace_style` — the liquid_dnb base, user 2026-06-24): the
      profile's `music_prompt` is a complete, self-contained caption — it already
      names the genre, the production AND the vocal character — so ACE is driven by
      that ONE prompt plus the generation PARAMS (bpm, key, duration, instrumental
      flag). For an instrumental take we append "instrumental, no vocals" so the
      prompt's vocal line is dropped (the `instrumental=` param is the real driver;
      this reinforces it). For a vocal take the prompt's own vocal description carries
      it — nothing extra is layered on ("one prompt + basic settings").

    * LEGACY (`ace_style` set — forks / other genres): the older, deliberately SHORT
      caption = display_name + compact `ace_style`, with the vocal/instrumental switch
      and voice appended here. ACE follows that focused caption well, so it is kept
      unchanged. (The full instrument-laden SA3 prompt once pulled ACE off-genre via
      the random `lead_pool`; a single curated `music_prompt` does not, which is why
      the single-prompt path is safe.)

    Tempo is NEVER baked into the caption text (ACE tutorial: fix metadata in PARAMS,
    not caption text — generate_one passes the `bpm` param; a text BPM conflicts with it).

    `style_override` (legacy path only): the flavour pre-picked by `pick_ace_style`, used instead of
    sampling `ace_style_pool` here — so the caller can pair the flavour with its key (`ace_keyscale_for`)
    and its singer (`voice_override` from `ace_voice_for`).

    `prompt_add_pool` (single-prompt path only, optional): a small set of short, LoRA-achievable
    flavour add-ons — one sampled per take and appended, so takes in a batch don't share the
    IDENTICAL caption (mirrors the legacy path's `ace_style_pool` anti-sameness lever). Absent →
    caption is unchanged from before this field existed.
    """
    ace_style = genre.get("ace_style")
    if not ace_style:
        # music_prompt_pool (optional): sample the WHOLE caption from a pool of full,
        # internally-coherent captions, so tracks stop sharing ONE fixed melodic/textural
        # DNA (the caption drives ~70% of ACE's output; prompt_add_pool only tweaks a short
        # accent on top of a fixed caption, which can't change the melody). Each entry is one
        # dominant aesthetic (research: don't mix clashing aesthetics in one caption — vary
        # them ACROSS takes). Absent -> falls back to the single music_prompt (unchanged).
        cap_pool = genre.get("music_prompt_pool")
        parts = [rng.choice(cap_pool) if cap_pool else genre["music_prompt"]]
        # NO "instrumental, no vocals" text (user 2026-07-01: it produced trash music). The
        # `instrumental=` param + the `[Instrumental]` lyrics token are the real drivers — the
        # caption text was redundant reinforcement that fought the DiT. Vocal takes still append
        # their singer below (ALLOW_VOCALS=1 flips is_instrumental).
        if not is_instrumental(genre):
            # Vocal take. OPT-IN singer variety: if the profile sets `vocal.voice_pool`,
            # sample ONE singer per run and append it (the music_prompt is production-only,
            # so the volume's vocal takes alternate between e.g. an airy topline and a soul
            # diva). Without a pool we append nothing — the voice stays baked in music_prompt
            # (unchanged behaviour for every other single-prompt profile).
            pool = (genre.get("vocal") or {}).get("voice_pool")
            voice = voice_override or (rng.choice(pool) if pool else None)
            if voice:
                parts.append(voice)
        pool = genre.get("prompt_add_pool")
        if pool:
            parts.append(rng.choice(pool))
        parts += pick_effects(genre, rng)
        return ", ".join(parts)

    style = genre.get("display_name", genre["name"]).lower()
    parts = [style, ace_style]
    # `ace_style_pool` (optional): a SMALL set of distinct caption flavours, one sampled per
    # run. This is the anti-sameness lever for ACE-driven instrumental genres — the *_pool /
    # prompt_variations fields only feed SA3's build_prompt, so without this an ACE caption is
    # identical every run (only the bpm/key params vary) and tracks sound the same.
    ace_variations = genre.get("ace_style_pool")
    if style_override is not None:
        parts.append(style_override)          # flavour pre-picked by pick_ace_style (key-paired)
    elif ace_variations:
        parts.append(rng.choice(ace_variations))
    # NO "instrumental, no vocals" text on instrumental takes (user 2026-07-01: trash music).
    # The `instrumental=` param + `[Instrumental]` lyrics token carry it; the caption text was
    # redundant and steered the DiT badly. Only a vocal take appends its mix framing + singer.
    if not is_instrumental(genre):
        # A sung vocal. DEFAULT: emphasize a clear, up-front lead so the voice doesn't
        # collapse into the bed (ACE-Step's docs warn a caption fighting the lyrics buries
        # the voice). A profile can OVERRIDE this mix framing via `vocal.mix` — e.g.
        # vaporwave WANTS the voice synthed and half-submerged ("sometimes inaudible"), the
        # opposite of a clear DnB lead. Gender/character still comes from `voice`/DEFAULT_VOICE.
        vocal = genre.get("vocal") or {}
        # Neutral default — NO forced "mixed up front" (user 2026-07-01: it shoved every legacy vocal
        # genre's voice forward like a pop lead, wrong for e.g. techno's half-submerged texture). A
        # genre that wants a specific placement sets `vocal.mix` (techno = submerged; a lead genre =
        # forward). Default just marks presence, not position.
        mix = vocal.get("mix", "with a lead vocal")
        parts.append(mix)
        # Singer sound profile. `voice_override` = the per-flavour voice pre-picked by the caller
        # (paired to the flavour via ace_voice_for) — so modern gets the airy topline, classic the
        # soul-diva. Falls back to the single `voice` when no flavour was picked.
        parts.append(voice_override or vocal.get("voice", DEFAULT_VOICE))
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
    # `bpm_pool` (discrete values) takes priority over `bpm_range` (uniform). A pool
    # reproduces a NON-uniform / multi-modal tempo spread (e.g. vaporwave's bimodal
    # slow-sample ~70-96 + faster ~129-162 clusters) that a flat range can't express.
    pool = genre.get("bpm_pool")
    if pool:
        return int(rng.choice(pool))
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


def vocal_keyscale(genre: dict, rng: random.Random | None = None) -> str:
    """The key to pin for ACE-Step. `vocal.keyscale_pool` (sampled per run) takes priority
    over a single `vocal.keyscale`, so a genre can VARY its key across tracks instead of
    pinning one. Falls back to the low-minor default. rng=None (callers without one) skips
    the pool and uses the fixed key."""
    vocal = genre.get("vocal") or {}
    pool = vocal.get("keyscale_pool")
    if pool and rng is not None:
        return rng.choice(pool)
    return vocal.get("keyscale", DEFAULT_KEYSCALE)


def pick_ace_style(genre: dict, rng: random.Random) -> tuple[int | None, str | None]:
    """Sample ONE `ace_style_pool` flavour, returning (index, text). The index lets the caller pick
    the matching per-flavour key from `ace_keyscale_pools` so flavour and key stay PAIRED (festive
    keys with the festive flavour, etc.). Mirrors build_caption's gate: the pool is only used on the
    LEGACY path (`ace_style` truthy); on the single-prompt path (or no pool) returns (None, None) so
    the caller falls back to `vocal_keyscale`."""
    if not genre.get("ace_style"):
        return None, None
    pool = genre.get("ace_style_pool")
    if not pool:
        return None, None
    # `ace_flavour_lock` (optional): pin to ONE flavour index instead of sampling — used to PARK a
    # flavour that isn't ready (e.g. classic DnB pending its own LoRA) without deleting its pools.
    lock = genre.get("ace_flavour_lock")
    if lock is not None and 0 <= lock < len(pool):
        return lock, pool[lock]
    i = rng.randrange(len(pool))
    return i, pool[i]


def ace_keyscale_for(genre: dict, idx: int | None, rng: random.Random) -> str | None:
    """The key paired to a chosen flavour: sample from `ace_keyscale_pools[idx]` (parallel to
    `ace_style_pool`) when present. None → caller falls back to `vocal_keyscale` (pinned/pool key)."""
    pools = genre.get("ace_keyscale_pools")
    if pools and idx is not None and idx < len(pools) and pools[idx]:
        return rng.choice(pools[idx])
    return None


def ace_voice_for(genre: dict, idx: int | None, rng: random.Random) -> str | None:
    """The singer sound-profile paired to a chosen flavour: sample from `ace_voice_pools[idx]`
    (parallel to `ace_style_pool`) when present — so modern→airy topline, classic→soul-diva. None →
    caller falls back to the single `vocal.voice`."""
    pools = genre.get("ace_voice_pools")
    if pools and idx is not None and idx < len(pools) and pools[idx]:
        return rng.choice(pools[idx])
    return None


def ace_bpm_for(genre: dict, idx: int | None, rng: random.Random) -> int | None:
    """The BPM paired to a chosen flavour: sample from `ace_bpm_pools[idx]` (parallel to
    `ace_style_pool`) when present — e.g. classic liquid can run a touch slower (165-170) than the
    modern canonical 174. None → caller falls back to `pick_bpm` (bpm_pool/bpm_range)."""
    pools = genre.get("ace_bpm_pools")
    if pools and idx is not None and idx < len(pools) and pools[idx]:
        return int(rng.choice(pools[idx]))
    return None


_SEC_PER_LINE = 7.0    # ~seconds a sung lyric line occupies (incl. its musical space)
_SEC_PER_BREAK = 18.0  # ~seconds for a section with no sung line ([Intro]/[Instrumental]/[Outro])


def _estimate_vocal_seconds(text: str) -> float:
    """Rough sung length of a lyric by COUNTING it: each sung line ≈ _SEC_PER_LINE, each section
    with no sung line ([Intro]/[Instrumental]/[Outro]) ≈ _SEC_PER_BREAK. Deliberately approximate
    (±) — the agent sizes the lyric to a target up front, this just reads its length back."""
    sung = brk = 0
    for seg in re.split(r"\[[A-Za-z][^\]]*\]", text or "")[1:]:   # [0] = preamble before first tag
        n = sum(1 for ln in seg.splitlines() if ln.strip())
        sung += n
        brk += (n == 0)
    return _SEC_PER_LINE * sung + _SEC_PER_BREAK * brk


def duration_for(genre: dict, lyrics: str, instrumental: bool, rng: random.Random) -> float:
    """Target duration (seconds), clamped to the genre's kind range. NO structure pools:
    - INSTRUMENTAL → a uniformly-random length across `length_range_sec` (no long-bias). When the
      genre carries a `structure:` block the take's [Instrumental] token is replaced downstream by a
      length-scaled section skeleton (see techno_structure); otherwise ACE self-arranges the bare token.
    - VOCAL → COUNTED from the agent's lyrics (_estimate_vocal_seconds), clamped to
      `vocal_length_range_sec` (falls back to `length_range_sec`). The lyric is written to a target
      duration up front (see the write-lyrics skill); this reads its actual length back.
    Returns -1.0 (model-inferred) when the genre sets no range."""
    lr = genre.get("length_range_sec") if instrumental else (
        genre.get("vocal_length_range_sec") or genre.get("length_range_sec"))
    if not lr:
        return -1.0
    lo, hi = float(lr[0]), float(lr[1])
    if instrumental:
        return round(rng.uniform(lo, hi), 1)               # uniformly random across the range
    return round(max(lo, min(hi, _estimate_vocal_seconds(lyrics))), 1)


def instrumental_structure(genre: dict, dur: float, bpm: int, rng: random.Random) -> str:
    """Canonical section skeleton for an INSTRUMENTAL take — the string ACE reads as arrangement.

    A SINGLE linear arc, NOT repeating macro-cycles: TWO drops around ONE big breakdown; the
    post-breakdown re-tension is just another [Build] (no invented "[Rebuild]" — no guide names one).
    Length is carried by the `duration` PARAM (ACE stretches the arc) — it does NOT pile on stages: a
    long track has the same shape, just longer sections. A long DJ tool (> `long_track_sec`) gets ONE
    extra Breakdown→Build→Drop, capped (2 breakdowns max ever — a breakdown is the rare emotional
    event, not a metronome).

    The arc is DATA-DRIVEN per genre from the yaml `structure:` block:
    - `sections`: the ordered section tags BEFORE the auto-appended [Outro]. DEFAULT (unset) = the
      canonical techno arc `Build→Drop→Breakdown→Build→Drop` — NO cold [Intro] (user 2026-07-01: the
      sparse DJ mix-in is dead air for a LISTENING channel, open on the [Build]).
    - DnB (research 2026-07-01) OVERRIDES `sections` to open on a MUSICAL [Intro] — a melodic
      piano/pad signpost that IS the liquid appeal, the opposite of techno's dead-air intro.
    - `long_extra`: the sections added past `long_track_sec` (default = one Breakdown→Build→Drop).
    - `sections_pool` / `long_extra_pool` (PHASE 3, 2026-07-08): a genre may instead carry SEVERAL
      archetypes of its one lane — this samples ONE per take (index-paired, like
      `ace_style_pool`/`ace_voice_pools`) for cross-take variety. Every archetype still obeys the
      2-breakdowns-ever cap; `long_extra_pool[i]` exists so a pool entry that is already at 2 doesn't
      earn a 3rd. Pool wins over `sections` when present. Live in `liquid_dnb` (4),
      `progressive_techno` (2), `citypop_mallsoft` (3).

    Returns the bare "[Instrumental]" token when the genre has no `structure:` block or duration is
    unknown (dur<0). ACE reads the tags as HINTS — tune by ear. (`rng` picks the pool archetype;
    with a plain `sections` list the arc is deterministic. `bpm` kept for API symmetry.)"""
    st = genre.get("structure")
    if not st or dur <= 0:
        return "[Instrumental]"
    is_long = dur > st.get("long_track_sec", 360)
    pool = st.get("sections_pool")
    if pool:                                    # multiple archetypes — sample ONE, index-paired
        idx = rng.randrange(len(pool))          # with long_extra_pool (like ace_style_pool/ace_voice_pools)
        sections = list(pool[idx])
        if is_long:
            extra_pool = st.get("long_extra_pool")
            sections += list(extra_pool[idx]) if extra_pool else list(st.get("long_extra") or ["[Breakdown]", "[Build]", "[Drop]"])
    else:
        sections = list(st.get("sections") or ["[Build]", "[Drop]", "[Breakdown]", "[Build]", "[Drop]"])
        if is_long:                             # long track → ONE extra breakdown + peak
            sections += list(st.get("long_extra") or ["[Breakdown]", "[Build]", "[Drop]"])
    sections.append("[Outro]")
    return "\n".join(sections)
