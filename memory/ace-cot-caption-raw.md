---
name: ace-cot-caption-raw
description: ACE text2music now feeds our caption to the DiT VERBATIM (use_cot_caption=False); LM was silently paraphrasing it; Repaint + Lyrics-Alignment-Score documented but not built
metadata: 
  node_type: memory
  type: project
  originSessionId: 675190f8-cb01-44a1-aecf-1df78086b9f9
---

2026-06-25 (from the ACE-Step 1.5 "Ultimate Guide" tutorial, verified against installed code):

**use_cot_caption finding + fix.** ACE `GenerationParams` defaults `use_cot_caption=True` /
`use_cot_metas=True`. With `thinking=True` (our text2music path) the 5Hz LM PARAPHRASES/expands our
caption via Chain-of-Thought *before the DiT sees it*. The only bypass is `has_all_metas` (needs
**bpm+keyscale+timesig+duration ALL pinned**) — at the time we left KEY free (`DEFAULT_KEYSCALE=""`),
so the bypass never fired and the rewrite was **silently active on every render**. (UPDATE 2026-06-26:
key is now PINNED per profile and timesig="4", but DURATION is now model-inferred (`-1.0`), so the
bypass STILL doesn't fire — which is moot, `use_cot_caption=False` is our explicit control regardless.
See [[ace-turbo-shift-dcw-clean]].) Our captions are the dense, A/B-tuned, LoRA-matched kind the
DiT should receive unmodified. **Fix: `ace15.USE_COT_CAPTION=False`** (passed on text2music params;
`--cot-caption` re-enables for A/B). `thinking` + `use_cot_metas` stay ON (LM still plans audio codes
+ the model-inferred duration; key is now PINNED per profile, not free). Verified: `inference.py:805` (`dit_input_caption = lm_generated_metadata.get("caption", …)`),
`llm_inference.py:1249` (has_all_metas), `:1393` (`skip_caption = not use_cot_caption`). Cover path
unaffected — `cover` is a skip-LM task and passes its caption straight through.

**Documented-not-built (user chose "Neither now", 2026-06-25):** **Repaint** (regenerate only a
3–90 s region of a keeper — surgical fix vs full re-roll; also infinite-length + stitching) and the
**DiT Lyrics Alignment Score** (ACE's built-in vocal↔lyric alignment metric — candidate for vocal
take-selection beyond Audiobox PQ/CE). Both live in CLAUDE.md as options.

**Lyric craft from the tutorial:** added the ~6–10 syllables/line + same-position ±1–2 rule to
`lyrics/LYRIC_CRAFT.md §9` (ACE aligns syllables to the beat grid). The other ACE lyric levers
(UPPERCASE intensity, `(parens)` backing vocals, `[Section - descriptor]` perf tags) were
NOT wired into the model-facing prompt — user kept bare canonical tags. See [[ace-turbo-shift-dcw-clean]].
