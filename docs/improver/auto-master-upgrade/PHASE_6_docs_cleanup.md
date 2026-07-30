# Phase 6 — Retire superseded scripts + sync every doc (last)

Run only after Phases 1–5 are verified. Docs-only + guarded deletions.

---

## Task 6.1 — Retire dead scripts

- `Mastering/scripts/matchering_master.py` — STUDIO_MASTER_PLAN already says "superseded — drop".
  Delete (git history is the backup).
- `Mastering/scripts/master_score.py` — MASTERING_TODO item 5 says retire/merge. Check nothing
  imports/shells it first (grep `master_score` repo-wide; `auto_master.py` may — if so, LEAVE it
  and note why, since `auto_master.py` is the documented heavy-escalation path). Delete only if
  orphaned.
- `dynamics_expand.py` — was kept as a documented unwired standalone, then **deleted 2026-07-31** as
  dead code (nothing imports or shells it; the agent instructions forbid running it). In git history.
- `Mastering/work/techno_21d0e3da/`: keep `src.wav` + the graded master (it's the bench pair);
  delete nothing else without checking the bench protocol uses it.

### VERIFY
Repo-wide grep shows zero references to deleted files (incl. docs/, .claude/skills/,
.claude/agents/, and the memory dir).

---

## Task 6.2 — Sync docs/skills/memories to the new reality

Use the `author-context` skill rules — keep entry points lean, depth in the referenced docs.
Update, in this order:

- `.claude/agents/auto-master.md` — already touched in Phases 2/4/5; do a final consistency pass
  (sweep mode, `--optimize` default, stem batch recipe, reduced stem set, no contradictions
  between sections).
- `Mastering/STUDIO_MASTER_PLAN.md` — mark 1c/1d DONE with one-line pointers; note the sweep
  clamp fix.
- `docs/improver/MASTERING_TODO.md` — check off items now done (1c/1d, the warm-speed
  nice-to-have, master_score retirement); add a pointer to this plan dir.
- `docs/MASTERING_PLAYBOOK.md` header block + `Mastering/README.md` — mention curve-aware grader,
  `--optimize`, sweep mode, stem speedups (2–4 lines each, pointers not prose).
- `docs/FULL_PROCESS.md` Stage 3 — the batch recipe (daemon + optional batch pre-extract), the
  `--optimize` call as the per-track default.
- Memory files (`C:\Users\elius\.claude\projects\C--Users-elius-Documents-projects-youtube-music-channel\memory\`):
  update `mastering-speed-optimizations.md` (new items), `objective-master-grader-loop.md`
  (`--optimize`, curve lane), `stem-mastering-path.md` (parallel + reduced set + batch extract).
  Update `MEMORY.md` hook lines if descriptions changed.

### VERIFY
Every doc edited actually names commands that exist (copy-paste one per doc against the bench
track); no doc still describes the hand-ladder sweep as the default.

---

## Task 6.3 — Final bench report

Re-master ONE track per genre with references (techno, dnb; citypop if a raw take exists) via the
new default path. Produce the final before/after table (time + score + gates) at the TOP of
`BENCH_LOG.md` and report it to the user. This is the phase's — and the project's — VERIFY.

---

## Rollback
Docs-only + deletions with git history. A single commit is acceptable for this phase.
