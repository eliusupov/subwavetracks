---
name: research-vocal-profile
description: Research a REAL vocal delivery online and wire it into a genre profile's randomly-chosen voice pool, driven by genre + ask. Use to add another singer type to a profile ("add a contrasting female vocal to DnB", "a deeper male voice", "make it sound like the classic Hospital soul singers"), so the volume's vocal takes alternate between real, grounded deliveries. NOT writing the whole profile prompt (craft-music-prompt); NOT lyrics (write-lyrics).
disable-model-invocation: false
---

# Research a vocal profile (genre + ask driven)

Add a singer to a genre profile that is **grounded in real material**, not invented adjectives,
and **randomly chosen** per vocal take. This is the repeatable version of how the DnB soul-diva
voice was added (2026-06-30). It produces ONE `vocal.voice_pool` entry, not a new genre — for the
whole profile prompt use **`craft-music-prompt`**; for lyrics use **`write-lyrics`**.

## Why research, not invent
The original DnB female voice was a hand-written descriptor, not sourced from any real vocalist —
which is why it was hard to add a *distinct* second one. A descriptor pinned to real artists +
their documented vocal traits gives ACE a concrete, contrasting target. Invented adjectives drift;
real references stay on-genre and genuinely different from each other.

## The mechanism (how "randomly chosen" works)
`profiles.build_caption` (single-prompt path) appends ONE voice sampled from `vocal.voice_pool`
per vocal take; the profile's `music_prompt` is **production-only** (no baked voice). No pool →
nothing is appended and the voice stays in `music_prompt` (legacy behaviour — don't touch those
profiles unless converting). So adding a voice = add a `voice_pool` entry; the random pick is free.
(`ace15.py` calls `build_caption(genre, rng, ...)` once per take, so the rng varies per track.)

## Procedure

1. **Read the ask + the profile.** Genre file = `config/genres/<genre>.yaml`. Note the existing
   `vocal.voice`/`voice_pool` so the new one is genuinely *contrasting*, not a near-duplicate. The
   ask drives the target (gender, era, "like X", "deeper", "soulful", "robotic", …).

2. **Research real material (WebSearch — mandatory).** Find real vocalists/tracks for THIS genre +
   ask and their documented vocal traits. Good queries: `<genre> female/male vocalists vocal style
   characteristics`, `<genre> <era/label> singers`, `"<named artist>" voice description`. Pull out
   concrete, audio-able traits: register (low/warm vs airy/high), texture (breathy, raspy,
   close-mic'd), delivery (soulful R&B runs, straight-sung, chopped), mix role (up-front lead vs
   submerged texture). Cite 2–3 real names/sources in your summary to the user.

3. **Write ONE tight descriptor** from the traits (12–25 words). Name the lineage/tradition, not the
   artist verbatim. Set the placement to the GENRE'S mix role via the profile's `vocal.mix` — a lead
   genre sits forward, a texture genre (e.g. melodic techno) sits low/submerged. Do NOT default to
   "mixed up front" (user 2026-07-01: that forced textures forward and they didn't fit the music).
   - **ACE register rule:** prefer **warm / low**; `airy / breathy / high` pushes ACE shrill and
     over-autotuned (see the ACE SFT vocal memory). A contrasting voice that is warmer is a feature.
   - Keep it on-genre — don't pull in off-genre solo instruments (they drag ACE off-genre).

4. **Wire it.** Add the descriptor to `config/genres/<genre>.yaml` under `vocal.voice_pool` (create
   the list if absent, seeding it with the current `vocal.voice` as the first entry, and STRIP any
   baked voice clause out of `music_prompt` so it's production-only). Comment each entry with its
   real-world reference. Leave `vocal.voice` as the single no-rng fallback + lyrics_llm reference.

5. **Verify (preview, don't trust the YAML).** Confirm both voices appear across seeds on vocal
   takes and the instrumental caption has NO voice clause:
   ```bash
   D:/ai-music/.venv/Scripts/python.exe -c "import os,random,sys; sys.path.insert(0,'src'); \
   os.environ['ALLOW_VOCALS']='1'; from music_channel import profiles as p; g=p.load_genre('<genre>'); \
   print({('soul' if 'soulful' in (c:=p.build_caption(g,random.Random(s))) else c.rsplit('production, ',1)[-1][:40]) for s in range(8)})"
   ```
   Then the real gate: a vocal take only "works" once it passes `quality.py` (PQ/CE) and sounds like
   the reference by ear. If ACE renders it shrill/autotuned, the fix is a warmer/lower descriptor or
   a lower `vocal.keyscale_pool` — not mastering.

## Checklist
- [ ] WebSearch done; 2–3 real references cited to the user.
- [ ] New descriptor is genuinely contrasting vs the existing voice(s), warm/low if it can be.
- [ ] `music_prompt` is production-only; every voice lives in `voice_pool`; first entry = old `voice`.
- [ ] Preview shows both voices across seeds; instrumental caption has no voice clause.
- [ ] Each `voice_pool` entry commented with its real-world lineage.
