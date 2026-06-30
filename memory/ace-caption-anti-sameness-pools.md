---
name: ace-caption-anti-sameness-pools
description: "ACE's build_caption IGNORES the SA3 *_pool/prompt_variations, so an ACE-only genre's caption is identical every run — the fix is the separate ace_style_pool / bpm_pool / keyscale_pool levers (vaporwave, 2026-06-28)"
metadata: 
  node_type: memory
  type: project
  originSessionId: 40cf15a7-672c-4d52-b3b3-0c1b3a863090
---

**Why an ACE-only instrumental genre sounds same-y, and the fix (2026-06-28, vaporwave).**

The `key_pool` / `lead_pool` / `mood_pool` / `prompt_variations` in a genre yaml **only feed
SA3's `profiles.build_prompt`**. `profiles.build_caption` (the ACE-Step path) does **not** read
them — on the legacy `ace_style` caption path the caption is the SAME string every run (only the
`bpm`/`keyscale` *params* vary). So for a genre that runs on ACE only (vaporwave), those rich
pools do nothing and tracks sound nearly identical. This was the root cause of "it sounds almost
the same," not the LoRA scale or temperature.

Three ACE-side levers, all sampled per run, added 2026-06-28:

- **`ace_style_pool`** (genre top-level) — a SMALL set (2–3) of distinct caption flavours;
  `build_caption`'s legacy path appends `rng.choice(pool)` after `ace_style`. The real
  anti-sameness fix. Keep them **textural** — a big lead *menu* pulls ACE off-genre (the DnB
  lesson); name at most the genre's OWN signature leads. Vaporwave has 3 (mallsoft-muzak /
  late-night city-pop / submerged plunderphonic).
- **`bpm_pool`** (genre top-level) — discrete list, priority over `bpm_range` in `pick_bpm`. Use
  for a NON-uniform/multi-modal tempo spread a flat uniform range can't express. Vaporwave's is
  bimodal (~70–96 slow-sample cluster + ~129–162 faster cluster), taken from the LoRA dataset's
  real BPMs (`D:\ai-music\vaporwave-tuner-workspace\dataset\dataset.json`).
- **`vocal.keyscale_pool`** — list of keys, sampled by `vocal_keyscale(genre, rng)`, priority over
  a single pinned `vocal.keyscale`. `rng=None` callers (ace15_base) skip it → fixed key. Vaporwave
  uses its dataset's key spread (jazzy majors + wistful minors).
- **GOTCHA — `bpm_pool` OVERRIDES `bpm_range` in pick_bpm, and forks INHERIT the pool.** A fork that
  wants a different tempo must override the **pool**, not just set `bpm_range` (which the inherited pool
  shadows → dead). Bit citypop_mallsoft (user 2026-06-30): it set `bpm_range:[60,72]` but inherited
  citypop's fast `bpm_pool` 70-162, so it generated at 70-162 until given its OWN `bpm_pool:[60..72]`.
  (Note `key_pool` is a *_pool of CHORD-DESCRIPTION TEXT for build_prompt, NOT the ACE keyscale param —
  citypop/mallsoft leave the keyscale param FREE and steer harmony via that text + the LoRA.)
- **`ace_keyscale_pools`** (liquid_dnb, user 2026-06-30) — list-of-lists PARALLEL to `ace_style_pool`
  by index, so the flavour and its key are PAIRED, not sampled independently: `profiles.pick_ace_style`
  picks ONE flavour index (legacy-path only), `ace_keyscale_for` draws its key from the matching pool;
  both `ace15.generate_one` + `ace15_base` pre-pick the flavour, pass it to `build_caption(style_override=)`,
  and key off the same index. Festive flavour → {A,E,F,G,C}m, classic → {A,E,D,F}m. Supersedes the
  single F-minor pin for liquid_dnb (volume now spans keys). See [[full-flow-orchestrator]].
- **`ace_voice_pools`** (liquid_dnb, user 2026-06-30) — same paired pattern as `ace_keyscale_pools`:
  per-flavour FEMALE singer sound-profiles parallel to `ace_style_pool`, picked by the SAME flavour
  index (`ace_voice_for` → `build_caption(voice_override=)`). Modern → bright airy topline, classic →
  soulful jazz-soul diva (described by SOUND, no artist names; real liquid-DnB archetypes). Single
  `vocal.voice` is the fallback (single-prompt path / forks / lyrics_llm female perspective).
- **`ace_bpm_pools`** (liquid_dnb, user 2026-06-30) — same paired pattern: per-flavour BPM parallel to
  `ace_style_pool` (`ace_bpm_for`, falls back to `pick_bpm`). Modern → 174 (canonical), classic →
  165-170 (slower/headsier). So flavour now drags style + key + voice + BPM together.
- **Classic vs Modern LYRIC register** (`lyrics/genres/liquid_dnb.md` §2.5): classic = the ache
  (intimate/restrained), modern = the lift (anthemic/euphoric/singalong). Same world + bans, different
  energy. **MODERN is now the active default** (user 2026-06-30) — set via the profile's
  `vocal.lyric_style` (overrides code `DEFAULT_LYRIC_STYLE` = the classic register).
- **PARK a flavour** (user 2026-06-30): `ace_flavour_lock: <idx>` pins `pick_ace_style` to one flavour
  instead of sampling. liquid_dnb sets `ace_flavour_lock: 0` → MODERN only; classic [1] (style/key/voice/
  bpm pools all intact, never deleted) returns when it gets its own LoRA — remove the line to re-enable
  random modern↔classic. Modern uses DnB LoRA **v2 @ 0.5**, lm_temperature 0.3, lm_cfg_scale 2.5
  ([[liquid-dnb-lora]]). Per-flavour lyric routing becomes a real gap only when classic is unparked
  (lyrics written before the flavour is sampled) — deferred follow-up.

Vaporwave also: **LoRA scale 0.35 → 0.7**, **`lm_temperature: 0.2`** (per-profile override; see
[[ace-turbo-shift-dcw-clean]] for the temperature precedence chain). Related: [[genre-initiator]],
[[two-engine-music-pipeline]].
