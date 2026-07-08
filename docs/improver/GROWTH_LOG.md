# GROWTH_LOG — per-volume packaging + analytics loop

Created 2026-07-08 (Phase 6 T2). Purpose: make packaging decisions (titles, thumbnails, use-case
phrasing) run on data from YouTube Studio instead of vibes, and give every volume's choice something
to cite.

## How to read Studio (there is no API read here — every non-structural cell below is filled by
hand, agent-assisted on request)

- **Impressions / CTR / traffic source split (search / suggested / browse %):** Studio → **Analytics**
  → **Reach** tab. CTR is "impressions click-through rate"; traffic sources are the stacked bar/table
  on the same tab.
- **Average view duration (AVD) / average % viewed:** Studio → **Analytics** → **Engagement** tab.
- **Top search terms:** Studio → **Content** → click the video → **Analytics** (video-level) →
  **Reach** → "YouTube search terms" card.
- **Subs gained:** Studio → **Analytics** → **Audience** tab (or the video-level Reach card, "Subscribers").

## Baseline rows

Snapshot BEFORE the Phase 4 keyword-first metadata ships, so later volumes have a control to compare
against. **Agent has no Studio access — metric cells are `?`, user fills them from Studio.**
Structural fields (volume, video ID, title, publish date) are pulled from each session's
`video/BUILD_LOG.md` / upload logs under `output/`.

| Vol | published | title (usecase) | thumb A/B verdict | impressions | CTR | AVD | avg % viewed | traffic: search/suggested/browse % | top search terms | subs gained | notes |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Mira Vol 1 — Liquid Drum & Bass (`4ZyVj533Fmk`) | 2026-06-26 (approx, from BUILD_LOG date) | Mira's Mix \| Liquid Drum & Bass \| Vol 1 (old brand-first form, pre-Phase-4) | n/a (no A/B run) | ? | ? | ? | ? | ? | ? | ? | Baseline / pre-Phase-4 title format. |
| Mira Vol 1 — City Pop (video ID unconfirmed — see note) | 2026-06-29 (approx, from BUILD_LOG date) | Mira × City Pop Vol 1 (old brand-first form) | n/a (no A/B run) | ? | ? | ? | ? | ? | ? | ? | Video ID not recorded in this session's BUILD_LOG; user confirm in Studio and fill in the row header. |
| Nadia Vol 1 — Progressive/Melodic Techno (`NKFR9rNcY7w`) | 2026-07-03 (remaster/re-upload date) | Nadia's Mix \| Progressive/Melodic Techno \| Vol 1 (old brand-first form) | n/a (no A/B run) | ? | ? | ? | ? | ? | ? | ? | Superseded an earlier upload (`ly1qT2smbjY`, deleted) after a B1 mastering fix; numbers should be read from the CURRENT id only. |
| Nadia Vol 1 — Liquid Drum & Bass | NOT YET UPLOADED | — | — | — | — | — | — | — | — | — | `output/nadia_vol1_dnb/video/BUILD_LOG.md` says private review only, no upload yet — not a baseline row until published; add its real row at publish time instead of backfilling this one. |

*("lost myself" single, `output/singles/lost myself/`, is also not yet (re-)uploaded — excluded for
the same reason; add its row when it ships.)*

## Review procedure

- At publish **+7 days** and **+28 days**, the user (or the agent on request — no Studio API read
  here, numbers are read manually) fills the row for that volume.
- **Each volume runs AT MOST ONE deliberate packaging experiment** (a title phrasing, a use-case
  choice, or a thumbnail axis) so the effect is attributable to that one change — record which
  experiment ran in `notes`.
- **Decision rules:**
  - CTR < 2% after 28 days → run a thumbnail/title experiment on the next volume.
  - AVD % viewed < 30% → run an intro/first-90-seconds experiment next (does the mix open on its
    strongest track? pair with the `sort-tracklist` skill's energy-arc ordering).
  - A search term recurs in Studio's "YouTube search terms" card → promote that phrase into the
    genre's `usecase_pool` (`config/genres/*.yaml`).
- **YAGNI guard:** no YouTube Analytics API build-out now. Revisit only if this manual loop proves
  too slow after ~3 volumes — note it here if so, don't pre-build it.

## Volume rows (fill going forward)

| Vol | published | title (usecase) | thumb A/B verdict | impressions | CTR | AVD | avg % viewed | traffic: search/suggested/browse % | top search terms | subs gained | notes |
|---|---|---|---|---|---|---|---|---|---|---|---|
| _(add each new volume's row here, +7d then +28d)_ | | | | | | | | | | | |
