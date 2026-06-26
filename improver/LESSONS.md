# Channel Growth Lessons

Notes distilled from outside YouTube-growth content (videos, articles, case
studies) — not about our generation pipeline (see root `CLAUDE.md` for that),
but about what actually drives views/revenue for a channel. Add one entry per
source as we come across something worth keeping; this is a running log, not
a one-time doc. See `STRATEGY.md` for the operating playbook these lessons
feed into.

## Entry format

- **Source:** title/link/date
- **Claim:** what the source says worked for them
- **Lesson:** the generalizable principle, stripped of hype
- **For SUB WAVE TRACKS:** concrete action, or "not applicable because X"

---

## 2026-06-18 — "$0 - $1,000/Day On A Secret YouTube Channel (To Prove It's Not Luck)"

- **Source:** https://www.youtube.com/watch?v=BePppCvXC-k (channel: WOLF
  Money, 626s, 620K views). Pulled via `yt-dlp` (already in this repo,
  `src/music_channel/download.py`'s tool) — actual auto-captions + info JSON,
  not a guess from search results. **Correction:** an earlier version of
  this entry, written before I could fetch the transcript, wrongly assumed
  this was a "faceless AI finance-niche" channel based on an unrelated
  Medium article with a similar title. The real video is a brand-new
  **Roblox gaming** channel (the game "99 Nights in the Forest"), built and
  filmed by a real person, not AI-generated.
- **Claim:** Started a new channel, picked an "outlier" video (one that
  hugely overperformed for its niche/channel size) and remade it with ~100x
  the production effort, because every other creator covering that game was
  doing low-effort daily uploads and nobody was doing high-effort long-form.
  First 1-2 videos sat at ~10 impressions/day for days (algorithm doesn't
  know the audience yet); some videos got pushed to ~zero people for no
  clear reason even by day 10-13. Hit monetization (1K subs + 4K watch
  hours) by video 4-5, with watch-time arriving faster than subs, so they
  shipped a Shorts video whose explicit ask was "subscribe" to close the
  subscriber gap. Their breakout video (3 weeks of editing, "outlier"
  thumbnails, ~34 min long) hit 600K views in 2 days at ~$6 RPM — longer
  runtime meant more ad slots and higher RPM — and crossed $1,000/day by the
  5th video; over ~90 days the channel made ~$24,000 (CAD) with $2,000 daily
  highs.
- **Lesson:** (1) Find a proven "outlier" format/video in your niche and
  out-produce it rather than inventing blind. (2) A niche saturated with
  low-effort uploads is an opening for high-effort ones, not a sign to
  avoid it. (3) Longer-form content can mean more ad slots → higher RPM, not
  just more total watch time. (4) New-channel cold start (near-zero
  impressions for 1-2 weeks even on videos that later pop) is normal —
  don't panic-reupload. (5) Track watch-hours and subscribers as two
  separate monetization gates; if one lags, address it directly (their fix
  was a Shorts-for-subs push).
- **For SUB WAVE TRACKS:** the gaming-specific tactics (mythbusting,
  survival-challenge formats, Roblox thumbnails) don't transfer. What does:
  - **"Outlier" reverse-engineering** — before baking more profiles, look at
    which existing liquid-DnB/mix-compilation videos (ours or competitors')
    *overperform* their channel's average, and figure out why (track
    selection, length, cover style, title), then deliberately out-produce
    that shape — same idea as auditing top channels, just sharpened to
    "find the outlier, not just the average."
  - **Video length → RPM lever**: our mixes are already long-form
    (multi-track compilations); worth checking real YouTube Studio RPM data
    once we have it to see if longer mixes earn a materially higher RPM,
    the way it did here.
  - **Cold-start patience**: expect near-zero impressions on our first
    uploads regardless of audio/QC quality — that's an algorithm-trust
    period, not a signal the pipeline is wrong.
  - **Monetization gates are dual** (subs AND watch hours) — once we have
    uploads live, track both, and if subs lag behind watch time, a short
    "subscribe" clip is a cheap, validated fix.
  - **Apply for monetization immediately on eligibility** — they lost weeks
    of watch hours to approval lag; don't sit on eligibility once it hits.
