# Memory index

Entry point to project memory. CLAUDE.md is the pipeline map; these are the recalled facts, grouped by area. Open a file for full detail.

## Working style & environment
- [Show prompt before generating](show-prompt-before-generating.md) — HAND-DRIVEN only: show full prompt + flags, get go-ahead BEFORE gen. SUPERSEDED in the autonomous FULL_PROCESS flow (no stop; launches auto-logged to output/LAUNCH_LOG.md by a PreToolUse hook)
- [No upload until user reviews](no-upload-until-user-reviews.md) — flow stops at "video built"; upload only after sign-off
- [Ask for clarification on specs](ask-for-clarification-on-specs.md) — ask on ambiguous specs before GPU-heavy/autonomous runs
- [Ask before long autonomous detours](ask-before-long-autonomous-detours.md) — check in before big pivots/rebuilds/multi-hour runs; don't rabbit-hole solo ("next time ask me", 2026-07-04)
- [Run generation in-session background](run-generation-in-session-background.md) — bg command here, not Task Scheduler (261-char bug); clear GPU if hung
- [Remote session reaps bg jobs](remote-session-reaps-bg-jobs.md) — in Remote Control session, run_in_background Bash jobs get KILLED; launch long GPU runs as a detached Start-Process (.ps1) + poll the log/PID
- [GPU job serialization](gpu-job-serialization.md) — CHECK GPU first (cloud session = often free); never overlap 2 loads (mutex); batch pools as ONE call; psutil not wmic
- [Background-run monitoring](background-run-monitoring.md) — never block chat on wait-loops; relay milestones live with ASCII bar + % + ETA
- [Always seedless generation](always-seedless-generation.md) — never pass --seed on any run
- [Agent does text when driving](agent-does-text-when-driving.md) — agent writes lyrics/names/metadata/cover-prompt + vision-QC; QWOPUS never loads
- [Validate LLM unload after lyrics](validate-llm-unload-after-lyrics.md) — verify unload (lms ps / nvidia-smi) before loading ACE
- [Never use C: drive](never-use-c-drive-nvme-only.md) — all caches/data on D:/E:; cache_env.py + junctions
- [Clean intermediate cache](clean-intermediate-cache.md) — delete stage intermediates; keep only deliverables
- [No duplicate scripts](feedback_no_duplicate_scripts.md) — extend an existing script with a flag, never a parallel one
- [Update context files after verified work](update-context-files-after-verified-work.md) — doc sync after verified work is mandatory, not an ask
- [Ask: document or automate when done](ask-document-or-automate-on-done.md) — on done: ask document it? automate it?
- [Follow FULL_PROCESS 1:1](follow-full-process-1to1.md) — execute the runbook verbatim/in-full; no silent shortcuts (auto-master not master_tracklist, run sort-tracklist skill, Kickoff TaskCreate, scenario-scout); deviate only if user says so, else ASK

## Music generation (engines, lyrics, pipeline)
- [Two-engine music pipeline](two-engine-music-pipeline.md) — SA3 instr + ACE 1.5 vocals, one orchestrator, shared profiles
- [Music output is FLAC](music-output-is-flac.md) — writes .flac everywhere; readers accept legacy .wav
- [Full-flow orchestrator](full-flow-orchestrator.md) — run_full_flow --mode prepare/assemble/remix; detached; custom order via NN prefixes
- [Vocals mixed volumes + effects off](instrumental-only-and-effects.md) — prepare = 12 instr + 12 vocal (6 enabled profiles, own lora.scale); effects OFF
- [Autonomous quality gate](autonomous-quality-gate.md) — per-genre PQ floors (quality_gate.py + --target loop); PQ = the only ear-matching metric; also the older PQ6.5/CE5.0 "not broken" floor; calibrate DOWN only for a wrongly-rejected GOOD track
- [ACE pt backend](ace15-pt-backend-unparks-vocals.md) — Windows runs ACE via backend="pt", no nano-vllm
- [ACE turbo shift + DCW](ace-turbo-shift-dcw-clean.md) — turbo recipe: shift 3.0 + DCW, 8 steps, key pinned, lm_cfg; temp LoRA-conditional
- [ACE vocal render settings](ace-sft-vocal-settings.md) — stay on turbo DiT (SFT broke it); fix vocals via keyscale + warm voice
- [ACE base premium path](ace15-base-premium-path.md) — ace15_base.py, empirical safe recipe (steps50/cfg7/no-levers); turbo levers alien it
- [ACE retake variance](ace-retake-variance.md) — 0.2–0.4 nudges a keeper (same blueprint); not a CLI flag yet
- [ACE caption raw to DiT](ace-cot-caption-raw.md) — USE_COT_CAPTION=False; the LM was silently paraphrasing captions
- [ACE caption anti-sameness pools](ace-caption-anti-sameness-pools.md) — ace_style_pool + bpm_pool + keyscale_pool; paired per-flavour pools; bpm_pool overrides bpm_range
- [Track-driven lyrics + metadata](track-driven-lyrics-and-metadata.md) — craft guideline + lyrics/ KB; blurb inferred from song titles
- [Lyrics diversity](lyrics-diversity.md) — brainstorm-5 directive + cross-song avoid-list + per-genre structure pool; LYRIC_CRAFT §14
- [Duration from structure](duration-from-structure.md) — instr = uniform random + canonical arc (techno drops the Intro, DnB keeps it); vocal = counted from lyrics
- [Vocal track names from lyrics](vocal-track-names-from-lyrics.md) — titles inferred from own lyrics; 4 candidates/call
- [Remix / inspiration mode](remix-inspiration-mode.md) — inspiration (analyze then original), NEVER cover (copyright-unsafe)
- [Multi-source volume workflow](multi-source-volume-workflow.md) — remix --input xN, combined report, then --reuse-report
- [LM Studio models](lmstudio-models-and-baker-llm.md) — QWOPUS text default (load FRAGILE — verify); gemma fallback; naming mostly one word
- [LM Studio GPU management](lmstudio-gpu-management.md) — gen_image.py unloads whatever LLM is loaded before art.py, reloads after

## Genres & LoRAs
- [Genre initiator](genre-initiator.md) — new-genre skill/agent; RESEARCH first (BPM/key/lyric/structure/duration); 2-3 forks
- [Liquid-DnB LoRA](liquid-dnb-lora.md) — v3 wired @ 0.5 (epoch_20, temp 0.4, lm_cfg 2.6); v2/v1 rollback; classic flavour parked
- [Music-LoRA genre-aware cut](music-lora-genre-aware-cut.md) — peak-centered build/drop/breakdown window; never energy-max-sum
- [Pendulum LoRA](pendulum-lora.md) — trained but profile BENCHED (disabled: true — bad music); single-prompt gotchas
- [Progressive techno](progressive-techno-genre-staged.md) — DONE: 3 profiles + LoRA ep200 @ 0.5; live
- [City Pop volume flow](citypop-volume-flow-locked.md) — citypop + mallsoft (base vaporwave dropped); LoRA 0.3, temp 0.4; cover = girl image only
- [Vaporwave lyrics are choppy](vaporwave-lyrics-are-choppy.md) — looped chopped found-phrase (Eccojams); per-genre lyric file overrides LYRIC_CRAFT

## Mastering
- [Mastering removed from pipeline](mastering-removed-from-pipeline.md) — generation = passthrough rename; MANDATORY pre-video master = master_tracklist.py
- [Mastering is genre-aware](mastering-genre-aware.md) — grader resolves genre (ask then CLAP detect) + per-genre reference; master_tracklist itself is genre-agnostic, safe on any genre
- [Objective master grader + loop + ears stack](objective-master-grader-loop.md) — master_grade.py PASS/FAIL vs commercial envelope + curve-aware SHAPE/tilt lane; auto_master_loop --optimize (default) drives Ozone/RX from a measured baseline, drive-coupled loudness sweep + CLEAN PASS (cleanliness outranks score, no early "regenerate" surrender); the LLM "ears" stack incl. demucs vocal-ratio
- [Stem mastering path](stem-mastering-path.md) — stem_master.py: fix each stem in isolation, lossless reassembly, grade; DEFAULT for VOCAL tracks (2026-07-10, caller passes vocal/instr), opt-in for instrumentals; parallel renders + genre-aware reduced set + batch extraction; final buss sweeps to its knee by default (--no-sweep opts out)
- [ACE native stem extract](ace15-native-stem-extract.md) — ace15_extract.py (base-only, skips LM); 12 track types; feeds stem mastering
- [Studio-master shape-match plan (DEFERRED)](studio-master-shape-match-plan.md) — build later: match each song to its genre's real-master CURVE; muffle = TILT (dark 6-10k + fizzy >14k), not level; 3 chain gaps
- [Mastering speed optimizations](mastering-speed-optimizations.md) — warm VST cache + shared grade decode + --instrumental skip-demucs + fixed loudnorm finalize + in-process master_try + lazy torch import + parallel/reduced/batch stem extraction; all proven zero-quality-loss
- [B1 macro-dynamics REMOVED](mastering-b1-removed.md) — dynamics_expand pumped 9/16 masters (flattened builds); get LRA from arrangement + not over-limiting (−14), never a post-hoc envelope ride

## Covers & images (the girls = the brand)
- [Character LoRA pipeline](character-lora-pipeline.md) — recurring girls, own WAI LoRA; sheet = single source of truth; per-girl hashtags; Mira=bwtgirl
- [Don't cover the cover girl](dont-cover-the-cover-girl.md) — never overlay text/badge/scrim on her image
- [Layered effects opt-in, applied last](layered-effects-opt-in-applied-last.md) — clean by default; a requested effect = FINAL pass after 4K
- [Compose heroes subtle + animatable](compose-heroes-subtle-animatable.md) — uncluttered bg (busy shimmers under Wan) but still catchy; name clothing colors
- [Shorts images separate from cover](shorts-images-separate-from-cover.md) — fresh vertical gens; scenarios CHARACTER-driven, not genre
- [Seasonal alignment](seasonal-alignment.md) — match the current real-world season; put the season IN the prompt
- [Cover image selection loop](cover-image-selection-loop.md) — seedless 4-candidate batches at 1080+hidiffusion, agent judges vs rubric, VERDICT.md; green-leak levers
- [Image QC checks character features](image-qc-check-character-features.md) — sheet-feature pass/fail = hard identity gate before scene scoring
- [Retro cover-art frame](retro-cover-art-frame.md) — cover_art.py HUD frame; native 4K via RENDER_SCALE
- [win98 now-playing highlight](win98-now-playing-highlight.md) — manual-only win98 frame; highlight advances per track
- [Cover folder refactor (deferred)](cover-folder-refactor-deferred.md) — moving cover scripts = deferred refactor (cache_env order load-bearing)
- [Auto-cover QC pipeline](auto-cover-qc-pipeline.md) — auto_cover.py girl+JDM stills; QWOPUS writes prompt + vision-screens; detached
- [Image-gen model upgrade](image-gen-model-upgrade.md) — art.py FLUX NF4 default + SDXL + Real-ESRGAN x4; tiled upscale; two-phase batches
- [WAI CLIP token budget](wai-clip-token-budget.md) — 77-token cap; ~52 left for --prompt with --character mira
- [WAI SFW negative](wai-sfw-negative.md) — NEGATIVE_SFW force-applied on every wai render; closed wardrobe still matters
- [Avoid handheld cup prop](avoid-handheld-cup-prop.md) — held mug/glass mangles hands; keep drinks resting or swap for hair/fabric/rain/railing motion
- [Count fingers hard gate](count-fingers-hard-gate.md) — zoom-crop every active hand and count fingers explicitly before approving; a full-frame read misses fusion

## Animation & Shorts
- [Cover idle composite](cover-idle-composite.md) — animate ONLY the frame's art window; wind boomerang + blinks + wink; loopify.py
- [Cover animation (Wan)](cover-animation-wan.md) — animate_cover.py Wan 2.2; engine = 5B base @ 50 steps; full doc docs/ANIMATION.md
- [I2V animation prompting](i2v-animation-prompting.md) — 720p-native, front-loaded LOCKS, anti-shimmer; subtle-to-moderate ONLY
- [Animation principles](animation-principles-reference.md) — docs/ANIMATION_PRINCIPLES.md: easing/weight/moving-holds + the retime method
- [Realism pass on every animation](realism-pass-on-every-animation.md) — always touch up, A/B vs original, keep the more realistic
- [60fps + motion QC](sixty-fps-and-motion-qc-tools.md) — interpolate.py (RIFE, cap 60) after loop-QC before 4K; motion_qc.py robotic check
- [Clip to Short dance pipeline](clip-to-short-dance-pipeline.md) — clip_to_short.py edits ONE Wan clip into a full Short; true 9:16, 60fps, 4K last
- [Never delete rendered clips](never-delete-rendered-clips.md) — NO exceptions, not even a losing take or superseded scenario; violated 2026-07-05, re-fixed in animation-fixer.md
- [Keep all passing takes](keep-all-passing-takes.md) — "picking a keeper" = every PASS take used together in the Short; delete ONLY on a genuine QC FAIL, never for "not the best"
- [Animation QC loop + budget](animation-qc-loop.md) — 3 takes/motion, QC, salvage before re-roll, autonomous re-render until keeper; budgets 1h idle / 2h Shorts
- [Shorts related-video link](shorts-related-video-link.md) — Studio-only "Related video"; the API can't set it
- [Pick a Short's music](pick-short-music.md) — analyze the mastered tracklist for the ad-worthy hook; music drives the comp; 4K last

## Video, YouTube & brand
- [Video stage: art + compile](video-stage-art-and-compile.md) — art.py + video.py; 4K default (YouTube tiers audio by resolution)
- [Video must be static](video-static-only.md) — mix videos static; effects are Shorts-only
- [Brand intro overlay](brand-intro-overlay.md) — beat-synced SUB WAVE TRACKS sting first ~12s on every MIX video (not Shorts); brand_intro.py, chroma_glitch default, applied last after 4K
- [Video always H.265](video-always-h265.md) — every deliverable HEVC; ffprobe before shipping
- [YouTube upload pipeline](youtube-upload-pipeline.md) — OAuth2 full `youtube` scope (re-consented 2026-07-08; playlists via --playlists); synthetic-media disclosure ON by default; 15-min unverified cap; native-res thumbnail
- [YouTube title + description guidelines](youtube-title-description-guidelines.md) — keyword-first: `<Genre> Mix — <usecase> | <Girl>'s Mix Vol N` (2026-07-08, supersedes girl-first); tight _blurb_system voice + genre name in first 2 lines; Shorts = first-person invite
- [Channel brand identity](channel-brand-identity.md) — SUB WAVE TRACKS / @subwavetracks; AI disclaimer removed; Ko-fi
- [Music distribution identity](music-distribution-identity.md) — Bandcamp + distributor; songwriter = Eli Usupov (passport spelling); rights line = SUB WAVE TRACKS; release_meta.py
