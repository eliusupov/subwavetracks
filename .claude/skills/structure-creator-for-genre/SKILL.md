---
name: structure-creator-for-genre
description: "Derive a genre's canonical instrumental arc (Intro/Build/Drop/Breakdown/Outro) so instrumentals get a crafted arc, not a bare [Instrumental] token. Use to add/redo a genre's structure. NOT the prompt (craft-music-prompt); NOT lyrics (write-lyrics)."
disable-model-invocation: false
---

# Structure creator for a genre (length-driven, research-grounded)

Instrumental takes today render the bare `[Instrumental]` token and ACE self-arranges blind — every
song comes out the same shape. This skill produces a **length-based structure spec** for a genre,
grounded in how real producers actually arrange it, so each instrumental gets a crafted,
length-appropriate section skeleton (fed to ACE as the section-tag string in place of
`[Instrumental]`). Output = a `structure:` block in `config/genres/<genre>.yaml`. Run this as a step
of **`new-genre`** for any instrumental genre.

## The one thing to internalize: a genre has ONE canonical arc, and a breakdown is RARE

- **Producers think in phrases (8-bar blocks), but ACE reads the section TAGS as loose hints**, not
  bar counts — so the deliverable is a short, correctly-*ordered* tag skeleton, not a bar calculator.
- **Length does NOT pile on stages.** The seductive-but-wrong instinct (that we shipped and reverted
  on techno, 2026-07-01) is "fill the bar budget with repeated Build→Drop→Breakdown cycles" — it
  spits out a breakdown every ~minute, which no real track does. **A breakdown is the rare emotional
  event.** Length is carried by the take's **duration param** (ACE stretches the same arc); the arc
  itself stays fixed. At most, a genuinely long DJ track earns **ONE** extra breakdown+peak — cap it
  (techno: 2 breakdowns *ever*).
- **The canonical techno arc** (incl. progressive/melodic): `Build→Drop→Breakdown→Build→Drop→Outro`.
  TWO drops around ONE breakdown; the post-breakdown re-tension is just another `[Build]` (there is NO
  `[Rebuild]` section — no guide names one). NOTE (user 2026-07-01): the classic long `[Intro]` mix-in
  was DROPPED for this channel — a cold DJ intro is dead air for LISTENERS (not a DJ set), so open on
  the `[Build]`. Weigh that per genre: a listening product wants to reach the hook fast. Other genres
  differ, but the discipline is the same: find the ONE real arc, don't multiply it by length.
- **Per-song variety comes from the AUDIO** (seedless renders, caption pool, key, BPM, duration) —
  NOT from reshuffling the skeleton. A fixed, correct arc + varied audio beats a random arc. The ONE
  exception, added 2026-07-08: a genre may carry 2–4 **researched archetypes of its own lane** in
  `sections_pool` (one sampled per take). That is not reshuffling — each entry is a real arrangement
  of that genre, and each still obeys the breakdown cap.

## Procedure

1. **Read the ask + the profile.** `config/genres/<genre>.yaml`. Note `bpm_range`/`bpm_pool` and
   `length_range_sec` — those set the bar budget and how many cycles fit.

2. **Research the REAL arrangement (WebSearch — mandatory).** Find how sound engineers structure
   THIS genre. Queries: `<genre> track structure arrangement bars phrases`, `how to arrange <genre>
   intro breakdown build`, `<genre> song structure producer`. Pull out concretely:
   - the **section vocabulary** — use ACE-STANDARD tags the model recognizes (`[Intro] [Build] [Drop]
     [Breakdown] [Outro]`), NOT invented ones. Techno (incl. *progressive/melodic*) is canonically
     five sections; the peak is a `[Drop]` even in prog (research 2026-07-01 overturned the old "prog
     has no drop, use `[Main]/[Rebuild]`" — no guide names a "rebuild", it's just the next drop). Other
     genres differ (house/trance), but still prefer recognized tags,
   - the **canonical arc** — the ONE real section order, using ACE-STANDARD tags (`[Intro] [Build]
     [Drop] [Breakdown] [Outro]`), NOT invented ones,
   - **how many breakdowns** a real track has (usually ONE; a long DJ track two — never one per minute),
   - **native length** (progressive runs long/8–12 min; peak-time tighter). Cite 2–3 sources.

3. **Write the canonical arc, then decide the ONE length lever.** State the fixed arc for the genre
   (techno: `Intro → Build → Drop → Breakdown → Build → Drop → Outro`). Length is the take's duration
   param stretching that arc — the ONLY thing length may change is adding **one** extra
   `Breakdown→Build→Drop` past a threshold, capped (do NOT scale breakdowns with length):
   - **normal length** → the fixed arc (one breakdown, two drops),
   - **long DJ track** (> a `long_track_sec` threshold) → one extra `Breakdown → Build → Drop` before
     the Outro, then STOP (cap 2 breakdowns).

4. **Author the `structure:` block** in `config/genres/<genre>.yaml` — the genre owns its own spec.
   Keep it minimal: the consuming builder emits a FIXED arc, so the block just needs the presence flag
   (opt-in) + the long-track threshold. Comment each field with its real-world basis. Shape:
   ```yaml
   structure:                # canonical instrumental arc (real-arrangement grounded); presence = opt-in
     sections: ["[Intro]", "[Build]", "[Drop]", "[Breakdown]", "[Build]", "[Drop]"]  # [Outro] auto-appended; OMIT to use the techno default (no [Intro])
     long_track_sec: 360     # > this ⇒ add ONE extra Breakdown→Build→Drop before the outro (cap 2)
   ```
   For cross-take variety, replace `sections` with **`sections_pool`** — 2–4 researched archetypes of
   the SAME lane, one sampled per take — plus an index-paired **`long_extra_pool`** (entry `i` is what
   archetype `i` earns past `long_track_sec`; an archetype already at 2 breakdowns gets only an extra
   Build→Drop, never a 3rd). Pool wins over `sections`. See `config/genres/liquid_dnb.yaml` (4
   archetypes) and `progressive_techno.yaml` (2) for the shape + how each entry is justified.
   The arc is **data-driven** — `profiles.instrumental_structure` reads `sections` straight from the
   block ([Outro] is auto-appended; `long_extra` optionally overrides the added Breakdown→Build→Drop).
   OMIT `sections` to inherit the default techno arc (Build→Drop→Breakdown→Build→Drop, no cold [Intro]).
   Set it to diverge — e.g. **DnB keeps a musical [Intro]** (research 2026-07-01: liquid's intro is the
   piano/pad signpost, not techno's dead-air DJ mix-in). **No code change needed** to add a genre now —
   just author the block. NOTE: yaml merge is SHALLOW, so a fork that tweaks one sub-key must restate
   the whole `structure:` block (see `liquid_dnb_male_pendulum`, which restates `sections` to drop
   `long_track_sec` to 330; and `citypop_mallsoft`, which restates a minimal loop over `citypop`'s song
   form). Genres done: **techno** (default build/drop arc), **DnB** (all 3 `liquid_dnb*`, keeps [Intro]),
   **city pop** (pop SONG FORM: [Intro][Verse][Chorus][Verse][Chorus][Bridge][Chorus] — verse/chorus,
   not build/drop), **mallsoft** (minimal loop [Intro][Verse][Verse] — ambient, no chorus/drop). Two
   families now: EDM build/drop (techno/DnB) vs song/loop (city pop/mallsoft) — research decides which.
   For non-EDM genres set `long_track_sec` ABOVE the length max so length never sprouts an EDM breakdown.

5. **Verify.** Sanity-check at both ends of `length_range_sec`: the short/normal end yields the fixed
   arc (exactly ONE breakdown), the long end yields at most one extra breakdown (cap 2), and it opens
   Intro / closes Outro. The real gate is by ear once takes render — a genre with the wrong vocabulary
   (e.g. a hard `[Drop]` where the genre grooves into its peak) sounds off no matter the tag math.

## Checklist
- [ ] WebSearch done; 2–3 real sources cited; the ONE canonical arc + real breakdown count identified.
- [ ] Tags are ACE-standard (`[Intro] [Build] [Drop] [Breakdown] [Outro]`) — no invented sections (no `[Rebuild]`).
- [ ] Length does **NOT** add stages beyond one capped extra breakdown; the duration param carries length.
- [ ] `structure:` block written to `config/genres/<genre>.yaml`, minimal + commented; Intro/Outro bookend.
- [ ] `sections` authored in the yaml block (data-driven — no `profiles.py` change needed), or omitted to inherit the techno default.
