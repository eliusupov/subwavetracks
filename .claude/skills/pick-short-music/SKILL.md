---
name: pick-short-music
description: Pick the MUSIC for a YouTube Short by ANALYZING the mix's final mastered tracklist — choose the most ad-worthy track + its catchiest beat-aligned hook segment, so the Short serves as an AD/teaser for the full mix. NOT random. Emits a spec the video-compositor composes the Short TO (length + beat-aligned loop + vibe), then 4K. Use before compositing any Short. NOT the compose itself (compose-video); NOT mix-ordering (sort-tracklist); NOT mastering (master-tracklist).
disable-model-invocation: false
---

# Pick a Short's music = the mix's catchiest hook, beat-aligned

A Short is an **ad for the mix**: it must lead with the single most engaging hook in the whole
tracklist so a scroller wants the full thing. So the music is **picked by analysis, never random**,
and it **drives the composition** — the Short's length, its loop seam, and its vibe all follow the
chosen segment. Run this BEFORE `compose-video`; hand its spec to the **video-compositor**.

Reuse the two tools that already exist — **don't reinvent**:
- `analyze_tracklist.py` (`.venv-baker`) → cross-track stats (BPM/RMS/RMS_std/brightness/key) = pick *which* track.
- `clip_to_short.best_section()` → the hottest N-second window of a track (energy+onset) = pick *which* segment.

## Inputs
- The mix's **final mastered `tracklist/`** (the same tracks the mix video ships) — analyze these, not raw takes.
- How many Shorts (one pick each, **distinct tracks**) + the target Short length (s).
- (optional) which clip each Short uses — only matters for the vibe match (calm pose ↔ calm segment).

## Method
1. **Which track (the AD).** Run `src/music_channel/analyze_tracklist.py <tracklist>`. Rank for *teaser-worthiness*, not
   mix-order: a Short hook wants **catchy + representative + energetic**, so prefer —
   - the **lead/up-front genre** of the mix (e.g. citypop hooks a scroller; ambient mallsoft drones don't),
   - **high RMS** (energy) and **high brightness** (airy/forward), with **healthy RMS_std** (it has a
     hook/build, not a flat pad),
   - a key/BPM near the mix's **median** (it represents the whole), and
   - **a vocal track if the mix has them** — a sung hook is the strongest ad (vocal tracks are named
     after their hook — see `src/music_channel/name_tracks.py`). Pick distinct tracks for multiple Shorts.
2. **Which segment (the HOOK).** `clip_to_short.best_section(track, dur)` returns the start of the
   hottest `dur`-long window (the chorus/drop). **Snap that start to a downbeat** (librosa
   `beat_track` → every 4th beat) so the segment — and the video's loop seam — land on the beat.
3. **Emit the spec** → write `shorts/MUSIC_PICK.md` (one block per Short): track path, `start_s`,
   `dur_s`, `bpm`, the downbeat grid (beat times in-window), and a one-line *why this is the ad*.

```bash
PY=D:/ai-music/.venv-baker/Scripts/python.exe   # librosa
TL=output/<session>/tracklist ; DUR=16.0 ; N=2
PYTHONUTF8=1 "$PY" - "$TL" "$DUR" "$N" <<'PY'
import sys, glob, os, numpy as np, librosa
sys.path.insert(0, "src/music_channel"); from clip_to_short import best_section
from pathlib import Path
tl, dur, n = sys.argv[1], float(sys.argv[2]), int(sys.argv[3])
fs = sorted(glob.glob(os.path.join(tl, "*.wav")) + glob.glob(os.path.join(tl, "*.flac")))
rows=[]
for f in fs:
    y,sr=librosa.load(f, sr=22050, mono=True, duration=90)
    rows.append((f, float(librosa.feature.rms(y=y).mean()),
                    float(librosa.feature.rms(y=y).std()),
                    float(librosa.feature.spectral_centroid(y=y,sr=sr).mean())))
def z(v):
    v=np.array(v); s=v.std() or 1.0; return (v-v.mean())/s
rms,std,bri=[z([r[i] for r in rows]) for i in (1,2,3)]
# teaser score: energy + airy/forward + has-a-hook dynamics. Bias to the lead genre by name.
score=rms+bri+0.5*std + np.array([0.6 if ("citypop" in Path(r[0]).name) else 0.0 for r in rows])
order=np.argsort(-score)
picked=[rows[i][0] for i in order[:n]]
out=["# MUSIC_PICK — Short music (analytic, ad-for-the-mix)\n"]
for k,f in enumerate(picked,1):
    start=best_section(Path(f), dur)                      # energy+onset hottest window
    y,sr=librosa.load(f, sr=22050, mono=True)
    bpm,beats=librosa.beat.beat_track(y=y, sr=sr)
    bt=librosa.frames_to_time(beats, sr=sr)
    downs=bt[::4]                                          # ~downbeats
    near=downs[np.argmin(np.abs(downs-start))] if len(downs) else start
    if near+dur>len(y)/sr: near=max(0.0,start)
    win=[round(float(b-near),2) for b in bt if near<=b<near+dur]
    out.append(f"## Short {k}: {Path(f).name}\n- start_s: {near:.2f}\n- dur_s: {dur}\n"
               f"- bpm: {float(bpm):.1f}\n- downbeat_offsets_in_window: {win[:1]+[w for w in win if w in downs-near][:8]}\n"
               f"- beat_offsets_in_window: {win}\n- why: top teaser score (energetic+bright hook)\n")
Path(tl).parent.joinpath("shorts","MUSIC_PICK.md").write_text("\n".join(out), encoding="utf-8")
print("\n".join(out))
PY
```

## Handoff to the compositor (music drives composition)
Give the **video-compositor** the `MUSIC_PICK.md`. It composes the Short **to the music** at 720p:
- **Length = `dur_s`** (loop/trim the pose clip to it — don't pick an arbitrary loop count).
- **Loop seam on a downbeat** — align the boomerang turnaround / loop point to a `downbeat_offset`
  so the repeat feels intentional, not random.
- **Vibe match** — a calm pose clip wants a calmer segment; a livelier clip can take the drop.
- Then **mux** the segment (`ffmpeg -ss start_s -t dur_s`), and **only then 4K-upscale the finished,
  music-locked Short** (the `CLAUDE.md` / "4K is the last step" rule).

## Notes
- **Analyze the MASTERED tracklist**, not raw takes — the Short must sound like the mix it ads.
- Seedless everywhere — never pin `--seed` on a production music/image/animation run
  (`docs/FULL_PROCESS.md`); the pick is deterministic from the audio, not RNG.
- For a quick "just add music" pass on an already-finished silent Short, you may mux the picked
  segment straight onto it (`-shortest`) without recomposing — but the proper flow composes to the
  music first (length + beat-aligned seam), since **music affects the composition**.
