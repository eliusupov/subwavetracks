# Channel Growth Strategy — what to do once we have real data

We have **zero YouTube Analytics data as of 2026-06-18** (first uploads are
still private / just went live). This is the playbook for what to *do* with
the data once it exists, written now so we don't improvise under the
pressure of a live channel. See `LESSONS.md` for the dated case-study notes
this strategy draws on (esp. the WOLF Money "outlier" lesson, 2026-06-18).
Revisit and rewrite this doc once the first real review happens — it's a
living plan, not fixed instructions.

## 0. Principle

Audio-side, we already close a quality loop: `quality_gate.py` scores every take
(PQ/CE) and the orchestrator regenerates failures until something passes.
**This strategy is the audience-side equivalent of that loop** — except the
"scorer" is real viewers (CTR, retention, RPM), and the thing being tuned
isn't the audio, it's everything wrapped around it: cover art, title,
length, upload cadence, and which genre/profile gets more renders.

## 1. Instrument before we need it — what to capture, and why

Per video, YouTube Studio/Analytics exposes:

| Metric | Tells us | Pipeline lever it points at |
|---|---|---|
| Impressions / CTR | Is the thumbnail+title earning the click | `cover_art.py` frame/illustration style, `metadata.py` `title_template` |
| Avg % viewed / retention curve | Does the mix hold attention, and where does it drop | track ordering, `mood_pool`/`lead_pool` choice, crossfade pacing, intro length |
| Watch time (hours) | Monetization gate #1 (need 4,000) | video length, upload volume |
| Subscribers gained / lost | Monetization gate #2 (need 1,000) | end screens, a subscribe-ask Short |
| RPM / estimated revenue | $ per view, varies by length + niche | `length_range_sec`, which genre fork |
| Traffic source (Browse/Suggested vs Search vs External) | Is the algorithm pushing us, or do we rely on search | if search-heavy, invest more in `metadata.py` keyword/tag tuning; if browse-heavy, lean into consistency over SEO |

**Local log:** track this per video in a simple dated table — e.g.
`docs/improver/PERFORMANCE.md` — the same convention `qc_report.md` already uses
for audio takes: one row per video with profile/genre, length, cover style,
title pattern, and the metrics above. Without this log, "which video did
better" becomes a memory exercise instead of a comparison.

**Future automation (not built, don't build yet):** `youtube_upload.py`
already has OAuth2 + a Data API v3 client for this channel (`client_secret.json`/
`token.json`). The YouTube Analytics API (v2) could reuse that same OAuth
flow with an added readonly scope to pull these metrics straight into
`PERFORMANCE.md` instead of manual copy-paste from Studio — worth building
once there's enough video history (10+ videos) to make automation pay for
itself, not before.

## 2. Phase 1 — cold start (videos 1 through ~10)

- **Expect near-zero impressions for 1-2+ weeks per video.** WOLF Money's
  channel had videos sit at ~10 impressions/day for 10-13 days before
  popping. Don't change the pipeline off 1-2 data points during this window
  — that's the algorithm building audience confidence, not a content
  problem.
- **Apply for monetization the moment we cross 1K subs + 4K watch hours** —
  don't sit on eligibility; every day of delay before applying is unmonetized
  watch time that never gets credited retroactively.
- **Track subs and watch-hours separately, weekly.** If watch-hours are
  outpacing subs (plausible for us — long mixes rack up watch time fast),
  the validated fix from the lesson is a short, explicit subscribe-ask
  clip, not more long-form content.
- **Deliberately vary genre/profile/cover style/length across these first
  videos**, even with zero data yet. If we accidentally ship 10 videos that
  are all near-identical (same fork, same length, same cover palette), we
  won't have anything to compare once the data arrives. Variation now is
  what makes Phase 2 possible.

## 3. Phase 2 — first real read of the data (~10 uploads or 4-6 weeks in)

Diagnose each video against the table in §1, then match the pattern to a
lever:

- **Low CTR + decent retention** → thumbnail/cover problem, not a content
  problem → iterate `cover_art.py` (palette, illustration density, title
  text treatment) before touching the audio pipeline at all.
- **Low retention + decent CTR** → people click, then bounce → pacing/genre
  problem → revisit `mood_pool`/`lead_pool` choice, breakdown placement, or
  `length_range_sec`.
- **High CTR + high retention but still low impressions** → this is still
  cold start / algorithm trust, not a content problem → stay patient,
  keep the cadence, don't "fix" what isn't broken.
- **RPM varies a lot between videos** → cross-reference against length and
  genre fork → if longer mixes consistently earn higher RPM (more ad slots,
  as in the lesson), that's a reason to lean longer, independent of view count.
- **Traffic source is mostly Browse/Suggested** → the algorithm already
  trusts us; protect that by keeping format/cadence consistent. **Mostly
  Search/External** → invest more in `metadata.py` title/tag keyword
  tuning, since we're not getting free algorithmic distribution yet.
- **Find our own "outlier"**: the WOLF Money play wasn't reacting to
  averages, it was finding the one video that hugely overperformed *its own
  channel's baseline* and asking why. Do the same once we have ≥10 videos:
  rank by views-per-day-since-upload (not raw views, which favors older
  videos), and dig into what's different about the top one — genre fork,
  cover style, title phrasing, length.

## 4. Phase 3 — feed findings back into the pipeline

- **Stop treating every genre fork equally.** `run_full_generation.py`
  currently globs every `config/genres/*.yaml` uniformly. Once a fork
  (`liquid_dnb`, `more_melody`, `breakdown`, etc.) is shown to outperform,
  deliberately weight future sessions toward it — more renders of the
  winning fork, fewer of consistently flat ones — instead of an even split.
- **Carry winning cover/title patterns forward** as the new default in
  `cover_art.py` / `metadata.py`'s `title_template`, not a one-off.
- **If RPM data favors longer videos**, that's a reason to consider a
  longer mix variant (more tracks per compile) — but only after the data
  says so, not speculatively.
- **If subscriber conversion is the persistent gap**, a small Shorts
  pipeline becomes worth scoping (it doesn't exist yet) — short, looped
  highlight clips with an explicit "subscribe for the full mix" CTA. Scope
  this only if Phase 2 data actually shows subs lagging watch-time, per the
  lesson's own fix.

## 5. Phase 4 — double down on outliers, one variable at a time

Once an outlier is identified, the instinct should be to make *more* in
that exact shape, not to spread bets evenly across all forks the way we do
today. But change **one variable per follow-up video** (cover style, OR
length, OR genre — not all three at once), so the next round of data is
still attributable to something specific instead of muddying three changes
into one result.

## 6. Guardrails against fooling ourselves

- **Minimum sample size before trusting a metric**: don't conclude
  anything about CTR from <1,000 impressions, or about retention/RPM from
  <2 weeks of a video's life — both are still settling during cold start.
- **One variable at a time** (§5) — otherwise we can't tell which change
  caused which result.
- **Log every review cycle as a dated entry** in `LESSONS.md` or
  `PERFORMANCE.md`, the same way audio QC already gets logged per session —
  so six months from now we have a trail of what we tried and what actually
  moved a number, not just a vague memory of it.
