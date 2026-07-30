---
name: author-context
description: Author or edit any context artifact the lean way — a skill (SKILL.md), a memory (+ MEMORY.md), or a context/doc file (CLAUDE.md, docs/). Use BEFORE creating or rewriting any of those so new context stays a small always-loaded entry point that invokes big on-demand detail, instead of re-bloating what loads every session. Covers the load model, per-type rules, and a pre-save checklist.
disable-model-invocation: false
---

# author-context

Keep context lean by design: **a small always-loaded entry point invokes big on-demand
detail.** Before writing, climb the gate — does this need to exist at all? Is it already
covered (add a line/flag instead of a new file)? Never duplicate what code, git, or another
doc already records.

## What loads when (the whole reason this matters)
| Artifact | Always loaded (the "small") | Loaded on demand (the "big") |
|---|---|---|
| Skill | `name` + `description` (frontmatter) | SKILL.md **body** — only when invoked |
| Memory | `MEMORY.md` index line + each file's `description:` | the memory **file body** — only on recall |
| Project context | `CLAUDE.md` (whole file) | every `docs/`/playbook — only when Read |

So: spend words in the "big" freely; ration them in the "small." Trim the small, keep the big detailed.

## Skills
- **Don't create one if a flag on an existing skill/script covers it** — extend, don't duplicate.
- **Description** = what it does · when to use (trigger phrases users actually say) · `NOT <x>
  (use <other-skill>)` disambiguation. Third person, one line, aim ≤ ~350 chars. The description
  is the *only* thing matched against — every trigger word + every NOT clause is load-bearing; cut
  prose, never triggers.
- **Body** = the procedure (commands, settings, gotchas). Keep it as detailed as it needs to be —
  it costs nothing until invoked. **Point to docs for deep reference; don't paste doc content in.**
- **Run a big AUTONOMOUS task skill in a subagent** with `context: fork` (+ `agent:`
  Explore/Plan/general-purpose, optional `effort:`): the body becomes the subagent's prompt, runs in
  an isolated context with no conversation history, and only a summary returns — keeping the body +
  all its tool churn out of the main context. **Only when the skill is one self-contained task with
  NO user interaction.** Do NOT fork: interactive/collaborative skills (show-prompt-then-approve,
  pick-by-eye, by-ear tuning, progress relay — they need conversation history), guideline/reference
  skills (no task → the fork returns nothing), or skills that already dispatch detached jobs (the
  heavy work is already out of context; forking only loses the progress relay).

## Memories
- **One fact per file.** Frontmatter `description:` is the recall key — make it specifically say
  when this memory is relevant. Body = the fact; for feedback/project add **Why:** / **How to apply:**.
- **`MEMORY.md`** = the grouped entry-point index: one tight line per memory under an area heading
  (`- [Title](file.md) — short hook`). Add the pointer line when you add a file.
- Cross-reference by **file path** (`docs/X.md`, `.claude/skills/y/SKILL.md`), not wikilinks — a
  path survives a file being folded or moved into a doc; a wikilink silently dangles.
  Convert relative dates to absolute. **Don't save what the repo/git/CLAUDE.md
  already records** — save the non-obvious. Update the existing file over making a duplicate; delete
  memories proven wrong.

## Context / doc files
- **`CLAUDE.md` is the lean map** — it points (`Detail → docs/X`), it doesn't inline depth. New
  deep detail goes in a doc; add/refresh a one-line pointer in CLAUDE.md.
- **Docs load only on demand → keep them detailed.** Don't "lean" a reference doc by gutting it;
  that loses hard-won detail for zero session savings.
- A doc gone stale: add a one-line **Superseded → see X** banner and trim to what's still cited;
  don't leave contradictory content, don't silently delete if breadcrumbs point at it.
- For subtree-specific rules, a nested `dir/CLAUDE.md` loads only when working there.

## Before you save — checklist
1. Does it need to exist? Could a line/flag in an existing artifact do it?
2. Right home? always-on vs on-demand (table above).
3. The "small" carries only triggers/recall-keys/pointers; the "big" carries the depth.
4. No duplication of code, git history, or another doc.
5. Added the index/pointer line (MEMORY.md / CLAUDE.md) if you created a new file.
