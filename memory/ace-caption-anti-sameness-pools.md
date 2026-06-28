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

Vaporwave also: **LoRA scale 0.35 → 0.7**, **`lm_temperature: 0.2`** (per-profile override; see
[[ace-turbo-shift-dcw-clean]] for the temperature precedence chain). Related: [[genre-initiator]],
[[two-engine-music-pipeline]].
