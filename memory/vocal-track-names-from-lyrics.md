---
name: vocal-track-names-from-lyrics
description: Vocal track names come from their own lyrics — titles generated in the same LLM call as the lyrics
metadata: 
  node_type: memory
  type: project
  originSessionId: a7dbe87d-5d65-4817-bc4b-eaef68fa06a3
---

Vocal tracks are named after what the lyrics are ABOUT — titles are INFERRED from the lyrics' theme
and mood (evocative, NOT verbatim phrases lifted from the words — user pref 2026-06-22). The SAME
`lyrics_llm.generate_lyrics_variants` call that writes the lyrics also returns FOUR title candidates
(marker `=== TITLES ===`, best-first). Returns `{"lyrics":..., "titles":[...]}`.

Why FOUR candidates, not one: the `name_registry` rejects names already used on past tracks, so a
single suggestion would often collide — `name_tracks._resolve_names` takes the first candidate still
free in registry+batch.

Flow: `ace15.generate_one` captures `titles` BEFORE `lyrics` is reassigned to the chosen arc, and
drops them in `<profile>_<seed>.lyrictitle` beside the wav. `name_tracks._resolve_names(candidates)`
prefers the first free candidate; instrumentals (no lyrics) and all-collided vocal slots fall back to
vibe-based `generate_names`. One batched LLM call for the leftovers. Same `sanitize` + "mostly one
word, lowercase" guideline as before. Sidecars deleted after naming (clean-intermediates rule).

Gotcha fixed: `write_lyrics`' old `{k:(v or FALLBACK_LYRICS) for k,v in variants.items()}` would have
turned an empty `titles` list into fallback lyric text — now arcs and titles are handled separately.

See [[instrumental-only-and-effects]] (the two-arc lyric structure these titles ride on).
