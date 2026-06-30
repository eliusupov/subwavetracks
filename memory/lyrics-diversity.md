---
name: lyrics-diversity
description: "lyrics came out same-y song-to-song (LLM mode collapse); fixed with a diversity directive + cross-song avoid-list in lyrics_llm"
metadata:
  type: project
---

2026-06-30: vocal lyrics across a volume were coming out too similar (every song ~"missing
someone at night"). Root cause = after the `Mood: X. Theme: Y.` driver was removed, every track got
an IDENTICAL brief (only persp + ~174 BPM, both constant), so QWOPUS collapsed to its typical RLHF
mode. Researched LLM diversity (Verbalized Sampling arXiv 2510.01171; divergent-convergent prompting)
and wired a fix into `lyrics_llm.py`:

- **Diversity directive in `_variants_system`** — brainstorm 5 distinct premises (different
  situation/object/POV/setting/time), SKIP the obvious high-probability default, prefer the
  <~10%-likely tail, then commit to the freshest and write only that (divergent→converge + VS tail).
- **Cross-song avoid-list** — `generate_lyrics_variants(avoid=[...])` injects "these hooks/themes are
  already taken by sibling songs, pick different". `ace15.write_lyrics` accumulates `first_hook()`
  (new helper = first [Chorus] line) of each prior song and threads it forward. This is the per-song
  DIFFERENTIATOR that replaces the removed Mood/Theme driver; the genre's emotional WORLD stays
  constant, the specific MOMENT varies.
- temperature stays 1.0 (widens words, not premises — necessary not sufficient).

Docs: full rationale + 4 levers in **`lyrics/LYRIC_CRAFT.md` §14** ("Diversity across songs");
re-distilled into `lyrics/GUIDELINE_PROMPT.md` (FRESHNESS-FIRST block + `{avoid}` field) and the
**`write-lyrics`** skill (steps 4–6). Verified: compiles, both avoid/no-avoid paths build + fall back.

**Why:** a volume is ~14 songs from the same model/prompt; without a per-song differentiator + an
explicit "leave your default" push, they homogenize. **How to apply:** to tune diversity edit
`LYRIC_CRAFT.md` §14 then re-distill `GUIDELINE_PROMPT.md` + `_variants_system`; when hand-writing a
batch, thread the avoid-list and lay songs side-by-side (same feeling ok, same song not). Related:
[[track-driven-lyrics-and-metadata]], [[ace-caption-anti-sameness-pools]], [[vocal-track-names-from-lyrics]].
