---
name: cover-folder-refactor-deferred
description: DEFERRED task — physically move cover-specific scripts into cover/scripts (the cover/ folder is currently docs+reference+map only)
metadata: 
  node_type: memory
  type: project
  originSessionId: b0d3b848-297a-4815-b5e8-fc427716fce7
---

The repo has a top-level `cover/` home (created 2026-06-28) holding cover **docs + reference renders +
a README map** — but the code still lives in `src/music_channel/`. User approved a **deferred** physical
move: relocate the cover-SPECIFIC scripts (`cover_art.py`, `auto_cover.py`, `loopify.py`,
`cover_depth.py`, `branding.py`) into `cover/scripts/` as a dedicated, tested refactor **after the
current Mira vaporwave Vol 1 ships** (don't do it mid-flow).

**Why deferred, not skipped:** a literal move breaks the pipeline — `cover_art.py` imports the
load-bearing `cache_env` (must precede torch) + `art` + `video` helpers, and the scripts are called by
path (`src/music_channel/cover_art.py`) in ~39 places across 10 files.

**How to apply when doing it:**
- Make `cover/scripts/` importable (sub-package or sys.path) and PRESERVE the `cache_env`-before-torch order.
- Update all ~39 path/import refs (run_full_flow.py has 6; metadata/gen_image/branding/tests too).
- Leave SHARED infra (`art.py`, `gen_image.py`) in the package — they drive character renders + Shorts, not just covers.
- Skills STAY in `.claude/skills/` (Claude Code only discovers them there) — junction `cover/skills/` → there if a cover/ mirror is wanted.
- Verify with a test cover render before calling it done.

See [[win98-now-playing-highlight]] (also a pending cover-stage code change) + [[no-duplicate-scripts]].
</content>
