---
name: ask-document-or-automate-on-done
description: "At the end of every confirmed-done piece of work, ASK the user: document it? and should it be automated? — finished work should become docs or automation, not redone by hand"
metadata: 
  node_type: memory
  type: feedback
  originSessionId: aa8256a8-8cae-41c5-9e40-955baad7dd4f
---

**HARD RULE (user, 2026-06-22):** at the end of EVERY piece of work, **once it's confirmed
done**, ASK the user two things before moving on:
1. **Document it?** — should this become or update docs (CLAUDE.md, a skill, a memory, a
   character sheet, an `docs/improver/` doc)?
2. **Automate it?** — should this become a reusable script / skill / hook / scheduled agent so
   it isn't done by hand again?

**Why:** the user wants every finished task to turn into durable leverage — captured as docs or
turned into automation. The end goal is that recurring work is *automated*, not manually
repeated; leaving a one-off as a one-off is the thing to avoid.

**How to apply:** make this the **closing checkpoint** of a confirmed-done task — a quick explicit
ask (AskUserQuestion or inline), then act on the answer. Don't silently skip it and don't assume
the answer. Pairs with [[update-context-files-after-verified-work]]: keeping *already-existing*
docs in sync with a verified change stays automatic (no ask), whereas this rule is about whether
to ADD new documentation or new automation for the work just completed.
