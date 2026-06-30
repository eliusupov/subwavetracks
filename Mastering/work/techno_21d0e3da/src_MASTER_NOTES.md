# Master notes — 21d0e3da (techno / progressive house)

**Source:** `C:\Users\elius\Downloads\21d0e3da-6d9d-b81f-9939-6484725b4aff.flac`
**Genre:** techno (user-stated; `detect_genre.py` independently → *progressive house* 0.539 / techno 0.472 → slug `techno`)
**Reference:** `techno_ref_stats.json` + `techno_ref_curve.npy` (built from 60 Progressive Collection Vol.19 masters)
**Path:** autonomous `auto_master_loop.py --stats techno_ref_stats.json` (hands-off, graded to PASS)

## Verdict
`*** STUDIO-QUALITY PASS (air at song ceiling -17.8) ***`
PQ 8.38 · CE 7.43 · sharp 1.853 · LUFS −14.0 · TP −3.2 · LRA 5.0 · crest 11.1 · mono −0.2

## Recipe (key flags)
`--air 6 --exciter 6` (over the loop's minimal base: `--hpf 30 --shaper 55 Heavy --dyneq-hi 2 --maxdrive 1.5 --ceiling -1`)

## What each move did (verified by the grader against the TECHNO envelope)
- **Accepted big bass (+22 over mid)** — correct for techno, NOT flattened (DnB ref would've cut it wrong).
- **Accepted woody +4.2 @ ~951 Hz** — normal drum body within the techno CLEAN ceiling, left alone.
- **`--air 6` + `--exciter 6`** — brightened the dull top toward the genre mean, stopped at the song's
  natural ceiling (−17.8) once EQ air maxed + harmonic rebuild plateaued. Only real corrective move.
- Levels normalized to −14 LUFS / −1 TP house target; mono clean.

## Deliverables (this folder)
`src_MASTERED.wav` (48k/24-bit) · `src_MASTERED.flac` · `src_MASTERED.mp3` (320k) · `src_MASTERED.wav.grade.json`

## Notes
- Mono check: −0.2 dB (clean, no low-end cancellation).
- The whole point: mastered against techno, not DnB — that's why the bass + woody knock were kept, not fought.
