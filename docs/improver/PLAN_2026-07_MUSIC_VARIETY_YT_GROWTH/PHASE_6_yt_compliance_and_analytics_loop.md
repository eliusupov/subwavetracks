# PHASE 6 — Compliance hygiene + the per-volume analytics loop

Status: DONE (2026-07-08) — synthetic-media default flipped to ON (verified against YouTube's current
policy: "AI generated music" requires disclosure regardless of visual realism); compliance checklist
added to FULL_PROCESS.md Stage 6; GROWTH_LOG.md created with 3 baseline rows (structural fields
known, metrics `?` pending user's Studio read) + 1 not-yet-published volume noted.
Depends on: Phase 4 (the loop measures the new metadata's effect).

## Goal
(a) The channel is explicitly clean under YouTube's 2026 inauthentic-content enforcement (AI music
is fine WITH disclosure + human curation; mass-produced channels get channel-level flags).
(b) A lightweight per-volume measurement loop so packaging decisions run on data, not vibes.

## Tasks

### T1 — Compliance hygiene checklist (one doc section, once)
Add a "Compliance" subsection to `docs/FULL_PROCESS.md` Stage 6:
1. **Synthetic-media disclosure**: `youtube_upload.py` already has `--synthetic-media`
   (`src/music_channel/youtube_upload.py:101-114`, default OFF with a reasoned comment: music +
   stylized anime girl isn't "realistic synthetic media"). Re-verify that reasoning against
   YouTube's CURRENT disclosure help page (WebSearch — policy moved in 2025/2026 toward broader AI
   disclosure); document the verdict + date in the code comment and the checklist. If current
   policy says AI-generated music should disclose, flip the flow's default to ON — a truthful
   toggle costs nothing; a missing one risks the channel.
2. **Human-curation evidence** (what separates us from mass-produced farms, per the 2026 policy):
   confirm each item is already true per volume and list them as the checklist — unique
   hand-picked tracklist (human track pick gate), original per-volume cover art, hand-written
   in-voice description, BUILD_LOG.md, custom thumbnail, no bulk-upload cadence (volumes are
   spaced). No new work — the point is the checklist EXISTS so it's checked, and that upload
   cadence stays deliberate (never dump many videos in one day).
3. Note the risk symmetry: do NOT add fake "commentary" or filler to look human — quality +
   curation signals are the defense, not decoration.

### T2 — `GROWTH_LOG.md` + the per-volume review procedure
1. Create `docs/improver/GROWTH_LOG.md` with a per-volume table template:
   `| Vol | published | title (usecase) | thumb A/B verdict | impressions | CTR | AVD | avg % viewed | traffic: search/suggested/browse % | top search terms | subs gained | notes |`
   plus a short "how to read Studio" key (Analytics → Reach for impressions/CTR/traffic sources;
   → Engagement for AVD; Content → video → Reach → "YouTube search terms" for queries).
2. Baseline row FIRST: before the Phase 4 metadata ships, snapshot the existing uploads' lifetime
   numbers (one row per published volume) — this is the control the new metadata is measured
   against.
3. Review procedure (append to the log file as a short header):
   - At publish +7 days and +28 days, the user (or agent on request — Studio has no API read here;
     numbers are read manually from Studio) fills the row.
   - Each volume runs AT MOST ONE deliberate packaging experiment (a title phrasing, a use-case
     choice, a thumbnail axis) so effects are attributable; record the experiment in `notes`.
   - Decision rules: CTR < 2% after 28d → thumbnail/title experiment next volume; AVD % viewed
     < 30% → intro/first-90-seconds experiment (does the mix open on its strongest track? pair
     with the `sort-tracklist` skill's energy-arc ordering); search terms recurring in Studio →
     promote that phrase into the genre's `usecase_pool`.
4. YAGNI guard: NO YouTube Analytics API build-out now. Revisit only if the manual loop proves
   too slow after ~3 volumes (note it in the log if so).

### T3 — Wire the loop into the runbook
One line in `docs/FULL_PROCESS.md` Stage 6 ("after publish: fill GROWTH_LOG baseline/+7d/+28d
rows") and a pointer from `docs/improver/MASTERING_TODO.md`-style docs index if one exists
(otherwise skip — the plan folder README is enough).

## Verification
- Checklist section exists and every item verified against the current channel state (walk one
  published volume through it).
- `GROWTH_LOG.md` exists with baseline rows filled from Studio (needs the user for Studio access
  if the agent has none — ask, don't guess numbers).
- The synthetic-media policy verdict is documented with source + date.

## Success criteria
- Every future volume: compliance checklist passes, log rows get filled, and the next volume's
  packaging choice cites the previous volume's data (the loop actually closes).
