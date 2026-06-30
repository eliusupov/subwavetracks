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
- **Lever 5 — vary the STRUCTURE, not just the words** (added 2026-06-30, follow-up): same-y persisted
  because every song got the SAME fixed section skeleton (Intro/Verse/Verse/Chorus/Chorus/Outro). Per
  *The Price of Format* (2025), a fixed-format template is a primary diversity-collapse driver that
  temperature can't fix. Fix = a per-genre **structure pool** (each `lyrics/genres/<g>.md` §4.5 lists
  4–6 genre-true forms — DnB: build-and-lift/hook-first/refrain-roller/double-lift/late-turn/linear;
  Pendulum: rock-anthem/battle-cry-first/stripped/breakdown-turn/single-stance/slow-burn; techno:
  where the mantra surfaces/fragments; citypop: how the loop is placed/decays). Pick one per track,
  lean on the brief, ROTATE across the batch, then let the form bend slightly (human feel). Code:
  `lyrics_llm.LYRIC_STRUCTURES` pool + `pick_structure(seed)` (DnB default, legacy/fallback path);
  `LYRIC_STRUCTURE_LONG` kept as a back-compat alias = pool[0]. §13 checklist + §14 side-by-side rule
  now also flag repeated structure.

Docs: full rationale + 5 levers in **`lyrics/LYRIC_CRAFT.md` §14** ("Diversity across songs") + each
genre file's §4.5 structure pool; re-distilled into `lyrics/GUIDELINE_PROMPT.md` (`{structure}` field)
and the **`write-lyrics`** skill (step 4). Verified: 28 tests pass; a 14-seed batch spans 5 forms not 1.

**Why:** a volume is MANY tracks (count varies, often past a dozen) and is usually MIXED across
profiles/styles — a DnB volume can hold liquid-vocal, liquid-instrumental AND Pendulum-style tracks
together. The collapse unit is *same-style siblings* (all liquid-vocal tracks share one prompt/voice →
they homogenize); cross-style tracks differ by construction, and instrumental tracks sit out (no
lyrics). So the levers fight sameness WITHIN each style group, and rotation/avoid-list operate per
style, each drawing its own structure pool. **How to apply:** to tune diversity edit
`LYRIC_CRAFT.md` §14 then re-distill `GUIDELINE_PROMPT.md` + `_variants_system`; when hand-writing a
batch, thread the avoid-list and lay songs side-by-side (same feeling ok, same song not). Related:
[[track-driven-lyrics-and-metadata]], [[ace-caption-anti-sameness-pools]], [[vocal-track-names-from-lyrics]].
