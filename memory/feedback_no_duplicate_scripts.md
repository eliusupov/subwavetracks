---
name: no-duplicate-scripts
description: "If a script already exists that does the task, use it — don't create a new one"
metadata: 
  node_type: memory
  type: feedback
  originSessionId: 1439d496-a802-4c03-9fd8-e1c16bdca9f8
---

Don't create a new script or skill if an existing one already covers the task.

**Why:** Duplicate scripts cause confusion and drift — two files doing the same thing, one gets updated and the other doesn't. User has corrected this twice.

**How to apply:** Before writing ANY new script or skill, check if `ace15.py`, `run_full_generation.py`, `run_full_flow.py`, or any other existing script/skill already does what's needed — or can with a small flag addition. Prefer adding a flag to an existing script over creating a parallel one. `generate_all.py` was a mistake — the right move was `ace15.py --count N`.
