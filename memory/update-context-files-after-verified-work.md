---
name: update-context-files-after-verified-work
description: "After completing a piece of work that's been verified, updating the relevant context files (CLAUDE.md, memory, skills) is mandatory, not optional"
metadata: 
  node_type: memory
  type: feedback
  originSessionId: 6b979b9c-db9a-4172-a7b6-41a835add5a5
---

After completing some work that has been **verified** (compiles / tested / confirmed
working by the user), updating the relevant context files is a **must** — not a "want me
to?" follow-up. Relevant files: `CLAUDE.md`, the memory files, and any affected
`.claude/skills/*/SKILL.md`.

**Why:** stale docs are worse than no docs — the next session reads them as ground truth.
The user has repeatedly had to ask for context updates after the fact; treat it as part of
"done," not a separate request.

**How to apply:** when a change is verified, immediately update every context file that
references the changed behavior (flags, resolutions, defaults, flow), in the same turn.
Don't ask permission to keep docs in sync — just do it and report what was updated.

**Distinct from [[ask-document-or-automate-on-done]]:** syncing docs that *already* describe the
changed behavior is automatic (no ask). Deciding whether to ADD *new* docs or *new* automation for
a finished task is the explicit end-of-work checkpoint — ask there.
