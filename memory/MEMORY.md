# Memory index

Entry point to project memory. CLAUDE.md is the pipeline map; these are the recalled facts, grouped by area. Open a file for full detail.

## Working style & environment
- [Show prompt before generating](show-prompt-before-generating.md) — always show the full prompt + non-default flags and get go-ahead BEFORE launching a gen
- [No upload until user reviews](no-upload-until-user-reviews.md) — never upload (even private) until the user sees the finished video + signs off; flow stops at "video built" for review/tuning
- [Ask for clarification on specs](ask-for-clarification-on-specs.md) — user WELCOMES clarifying questions on ambiguous specs before GPU-heavy/autonomous runs
- [Run generation in-session background](run-generation-in-session-background.md) — DEFAULT = run gen as a bg command here (not Task Scheduler, broken by 261-char limit); clear GPU if hung
- [GPU job serialization](gpu-job-serialization.md) — CHECK GPU before any GPU job (don't assume busy; cloud session = GPU often free → run foreground); if busy recheck after 5 min; never overlap 2 loads (ensure_gpu_free mutex); batch a pool as ONE call; psutil not wmic
- [Don't block chat on monitor loops](dont-block-chat-on-monitor-loops.md) — run long shells in background and keep talking; never freeze chat on wait-loops
- [Monitor updates during pipelines](feedback_monitor_updates.md) — relay milestone updates to chat as they arrive (% + ETA); user wants constant progress
- [Generation progress bar](generation-progress-bar.md) — render an ASCII progress bar in chat for gen status; compute from denoise steps × chain
- [Always seedless generation](always-seedless-generation.md) — always omit --seed on every music/image/animation run (fully random)
- [Agent does text when driving](agent-does-text-when-driving.md) — when a flow runs through this session, the AGENT writes lyrics/names/metadata/cover-prompt + vision-QC; QWOPUS never loads (no GPU swap)
- [Validate LLM unload after lyrics](validate-llm-unload-after-lyrics.md) — VERIFY the lyric LLM actually unloaded (lms ps / nvidia-smi) before loading ACE; don't trust the unload call
- [Never use C: drive — NVMe only](never-use-c-drive-nvme-only.md) — all caches/data pinned to D:/E:; cache_env.py + junctions
- [Clean intermediate cache](clean-intermediate-cache.md) — USER RULE: delete intermediate/cache files at every stage; keep only deliverables
- [No duplicate scripts](feedback_no_duplicate_scripts.md) — don't create new scripts/skills if one exists; add a flag instead
- [Update context files after verified work](update-context-files-after-verified-work.md) — when work is verified, updating CLAUDE.md/memory/skills is mandatory, not a follow-up ask
- [Ask: document or automate when done](ask-document-or-automate-on-done.md) — end-of-work: once a task is done, ASK document it? + automate it?

## Music generation (engines, lyrics, pipeline)
- [Two-engine music pipeline](two-engine-music-pipeline.md) — SA3 (instr) + ACE-Step 1.5 (vocals) behind one orchestrator, shared profiles (YuE + ACE-v1 removed)
- [Music output is FLAC](music-output-is-flac.md) — all music is FLAC now (was WAV); lossless but lighter/faster; writes .flac everywhere, readers accept both .flac + legacy .wav; master_tracklist codec-by-container
- [Full-flow orchestrator](full-flow-orchestrator.md) — run_full_flow.py --mode prepare/assemble (24 candidates + cover, pick into tracklist/, finish) or remix; detached
- [Vocals back (mixed volumes) + effects off](instrumental-only-and-effects.md) — prepare run = 12 instr + 12 vocal (6 enabled profiles, pendulum benched; last 2 sing, each at profile's own lora.scale); effects OFF
- [Music quality gate](music-quality-gate.md) — "off" is a generation problem; Audiobox PQ/CE gate + regenerate, not mastering; scoring SKIPPED in --takes flow
- [Autonomous quality gate (good/bad selector)](autonomous-quality-gate.md) — PQ is the ONLY metric that matched the user's ear (PMI/CE/CLAP/PAM/FAD failed); quality_gate.py per-genre PQ floor (techno 7.85) + run_full_generation --target loop; calibrate DOWN only for a "good" track wrongly rejected, never for "decent"
- [ACE-Step 1.5 pt backend unparks vocals](ace15-pt-backend-unparks-vocals.md) — Windows runs ACE without nano-vllm via backend="pt"
- [ACE turbo clean output: shift + DCW](ace-turbo-shift-dcw-clean.md) — turbo render recipe: shift=3.0 + DCW, steps=8, ode/euler, key pinned, bf16, WAV; lm_temperature LoRA-conditional
- [ACE vocal render settings](ace-sft-vocal-settings.md) — ACE 1.5 MUST stay on turbo DiT (SFT broke it); fix high/autotuned vocals via keyscale + warm voice, not the render
- [ACE base premium render path](ace15-base-premium-path.md) — non-distilled XL base = separate ace15_base.py; base/sft CFG path FRAGILE; SAFE recipe is empirical (steps50/cfg7/no-levers)
- [ACE retake variance (keeper variations)](ace-retake-variance.md) — retake_variance=0.2–0.4 nudges a keeper (same blueprint, re-sampled detail); not yet a CLI flag
- [ACE caption raw to DiT (use_cot_caption off)](ace-cot-caption-raw.md) — USE_COT_CAPTION=False feeds our caption to the DiT verbatim (LM was silently paraphrasing it)
- [ACE caption anti-sameness pools](ace-caption-anti-sameness-pools.md) — ACE caption is identical every run unless you add ace_style_pool + bpm_pool + keyscale_pool (anti same-y)
- [Track-driven lyrics + metadata](track-driven-lyrics-and-metadata.md) — lyrics from a CRAFT guideline + lyrics/ knowledge base (mood/theme driver removed); YT description inferred from song titles
- [Lyrics diversity](lyrics-diversity.md) — fixed same-y song-to-song lyrics (LLM mode collapse): diversity directive (brainstorm-5 + skip-the-obvious tail) + cross-song avoid-list of sibling hooks; LYRIC_CRAFT.md §14
- [Duration from structure](duration-from-structure.md) — NO structure pools (removed); instrumental duration = random leaning long, vocal = counted from the agent's lyrics; cap 4:15 instr / 3:45 vocal
- [Vocal track names from lyrics](vocal-track-names-from-lyrics.md) — vocal tracks named after their own hook; generate_lyrics_variants emits 4 title candidates per call
- [Remix / inspiration mode](remix-inspiration-mode.md) — make tracks from an input song via ACE "inspiration" (analyze→original), NOT cover (copyright-unsafe)
- [Multi-source volume workflow](multi-source-volume-workflow.md) — N-track volume, each inspired by a different source: remix --input xN → build_combined_report → run_full_flow --reuse-report
- [LM Studio models + baker LLM](lmstudio-models-and-baker-llm.md) — TEXT default = qwen QWOPUS (19.6GB, load FRAGILE — verify); gemma fallback; --llm 4-way; naming mostly one word
- [LM Studio GPU management](lmstudio-gpu-management.md) — gen_image.py auto-detects + unloads whatever LLM is loaded before art.py, reloads after

## Genres & LoRAs
- [Genre initiator](genre-initiator.md) — add a NEW genre (profile + own LoRA) via new-genre skill/agent; RESEARCH first; 2-3 forks; first = vaporwave (trained)
- [Liquid-DnB LoRA](liquid-dnb-lora.md) — v2 (800ep) WIRED as the modern-DnB default @ scale 0.5 (temp 0.3, lm_cfg 2.5); v1 kept as rollback
- [Music-LoRA genre-aware cut](music-lora-genre-aware-cut.md) — peak-centered build->drop->breakdown window per song (build_dataset.py --audio-dir); NEVER energy-max-sum; genre decides approach; see train-music-lora skill
- [Pendulum LoRA](pendulum-lora.md) — COMPLETE (epoch 400); profile single-prompt; default LoRA scale 0.5
- [Progressive techno genre done](progressive-techno-genre-staged.md) — prog_techno DONE: 3 profiles + dataset + LoRA (ep200 = final, wired @ scale 0.5); genre is live
- [City Pop volume flow locked](citypop-volume-flow-locked.md) — genre = City Pop (citypop + mallsoft; base vaporwave DROPPED); LoRA 0.3, temp 0.4; cover = girl image only; addon docs/genres/citypop.md
- [Vaporwave lyrics are choppy](vaporwave-lyrics-are-choppy.md) — vaporwave lyrics INVERT DnB/pop craft (one looped chopped found-phrase, Eccojams); lyrics/genres/<g>.md overrides LYRIC_CRAFT

## Mastering
- [Mastering removed from pipeline](mastering-removed-from-pipeline.md) — mastering gone from GENERATION (passthrough _master rename); MANDATORY pre-video master = master_tracklist.py
- [Mastering is genre-aware (ask→detect)](mastering-genre-aware.md) — Step 0 resolves genre, grades vs a per-genre reference (dnb/dnb_pendulum/techno); detect_genre.py CLAP detector; build_reference parallel + glob-safe
- [Mastering is genre-agnostic](mastering-is-genre-agnostic.md) — master_tracklist.py has no genre branch + preserves air → safe on any genre; the auto-master grader is now genre-aware ([[mastering-genre-aware]])
- [Objective master grader + autonomous loop](objective-master-grader-loop.md) — master_grade.py PASS/FAIL vs commercial envelope + auto_master_loop.py drives the full Ozone/RX rig with no ears
- [Auto-master agent](auto-master-agent.md) — autonomous per-song mastering (auto-master agent + auto_master.py); LLM "ears" stack; demucs stem-rebalance fixes a buried vocal
- [Stem mastering path](stem-mastering-path.md) — stem_master.py (opt-in): fix each stem in isolation, reassemble losslessly, grade; A/B beats 2-buss
- [ACE native stem extract](ace15-native-stem-extract.md) — ACE native extract (base/sft-only, skips LM); ace15_extract.py wraps it; 12 track types; feeds stem mastering

## Covers & images (the girls = the brand)
- [Character LoRA pipeline](character-lora-pipeline.md) — recurring named cover girls, each own WAI LoRA + documented personality (the girls ARE the brand); per-girl hashtags; Mira=bwtgirl
- [Don't cover the cover girl](dont-cover-the-cover-girl.md) — never overlay text/badge/scrim on the girl's image; she IS the brand; eye-catch from chrome/glow/color
- [Layered effects: opt-in, applied last](layered-effects-opt-in-applied-last.md) — effects (CRT/scanlines/vignette/grain/overlay) are ON-REQUEST not banned; default = clean composite; when requested, applied as the FINAL pass (after 4K upscale, baked once on the loop)
- [Compose heroes subtle + animatable](compose-heroes-subtle-animatable.md) — cover/Short heroes must be SUBTLE + uncluttered (they get Wan-animated; busy bgs shimmer); always name clothing color
- [Shorts images separate from cover](shorts-images-separate-from-cover.md) — Short heroes are FRESH gens (vertical 1080×1920), never reused from cover pool; scenarios are CHARACTER-driven (her hobbies/life), NOT the video's genre/theme
- [Seasonal alignment](seasonal-alignment.md) — covers/Shorts must match the CURRENT real-world season (Jun 2026 = summer → summer themes, no snow/winter); put the season IN the prompt or WAI drifts off-season
- [Cover image selection loop](cover-image-selection-loop.md) — hand cover pick: seedless batch → agent reads PNGs → judge vs rubric → re-render to new filenames; log in cover/pool/VERDICT.md
- [Image QC checks character features](image-qc-check-character-features.md) — ALWAYS verify a render matches the girl's sheet features (hair/eyes/skin/build/bust/face/nails) as a hard identity GATE before scene scoring
- [Retro cover-art frame](retro-cover-art-frame.md) — cover_art.py retro HUD frame; renders natively at 4K via RENDER_SCALE
- [win98 now-playing highlight](win98-now-playing-highlight.md) — win98/vaporwave cover must highlight the currently-playing track (advances per track); vaporwave default = dark bios+thumb preset
- [Cover folder refactor (deferred)](cover-folder-refactor-deferred.md) — moving cover scripts into cover/scripts is a DEFERRED refactor (after vaporwave Vol 1; load-bearing cache_env order)
- [Auto-cover QC pipeline](auto-cover-qc-pipeline.md) — auto_cover.py: anime girl + JDM car stills; QWOPUS writes prompt & vision-screens SDXL→FLUX img2img→upscale; detached
- [Image-gen model upgrade](image-gen-model-upgrade.md) — art.py dual-engine: FLUX.1-dev (NF4) default + SDXL alt + Real-ESRGAN x4 upscale
- [WAI/SDXL CLIP token budget](wai-clip-token-budget.md) — 77-token CLIP limit; with --character mira budget ~52 tokens for --prompt; art.py logs the count
- [WAI SFW negative (YouTube-safe)](wai-sfw-negative.md) — WAI is NSFW-trained → renders topless from tame prompts; art.py now force-applies NEGATIVE_SFW on every wai render; closed wardrobe still matters
- [Image gen 1080 + HiDiffusion → downscale 720](image-gen-1080-hidiffusion.md) — gen stills at 1080 +--hidiffusion for detail (cover=1920x1080, hero=1080x1920), downscale to 720 for animation; gen_image has --hidiffusion now; always name clothing colors

## Animation & Shorts
- [Cover idle composite](cover-idle-composite.md) — "alive cover": animate ONLY the frame's art window (boomerang-wind + blinks + glance + wink); loopify.py boomerang
- [Cover animation (Wan)](cover-animation-wan.md) — animate_cover.py: Wan 2.2 5B animates the cover girl into a seamless loop bg; full doc in ANIMATION.md
- [I2V animation prompting](i2v-animation-prompting.md) — prompt Wan TI2V-5B to animate a still → in-character anime clip; full doc = animate-character skill; 720p-native, front-loaded LOCKS, anti-shimmer recipe
- [Animation principles reference](animation-principles-reference.md) — docs/ANIMATION_PRINCIPLES.md = motion-craft (easing/weight/moving-holds/gravity) + the retime/timewarp method to humanize an I2V clip WITHOUT re-rendering
- [Realism pass on every animation](realism-pass-on-every-animation.md) — STANDING RULE: always realism-touch-up a clip you analyze, then A/B vs original and keep/recommend the more realistic one
- [60fps + motion QC tools](sixty-fps-and-motion-qc-tools.md) — interpolate.py (RIFE-v4.6, torch-free, cap 60) after loop-QC before 4K upscale; motion_qc.py = fast GPU-free robotic/smoothness QC
- [Clip → Short dance pipeline](clip-to-short-dance-pipeline.md) — turn ONE tiny Wan clip into a full dancing Short by editing (clip_to_short.py); interpolate→ease/sharp moves, off-beat, 60fps
- [Animation: 3 takes, keep best](animation-three-takes-keep-best.md) — future anim runs: 3 takes/motion, QC, keep best; if none pass keep rendering until a keeper (never ship a single take)
- [Autonomous re-render on QC fail](autonomous-rerender-on-qc-fail.md) — when a clip fails my QC, DEFAULT to re-rendering autonomously (loop until keeper); pipeline is an overnight autonomous loop; regional motion score for blink/foot beats
- [Render-time budget](render-time-budget.md) — autonomous budgets: idle/cover video = 1h TOTAL (incl. QC fails), 3 Shorts = 2h; ~10min/clip ⇒ ~6 idle renders; factor into motion count/takes/steps; cap the loop by wall-clock
- [Shorts related-video link](shorts-related-video-link.md) — link a Short to the full mix via Studio's "Related video" (Data API can't set it — manual per Short)
- [Pick a Short's music](pick-short-music.md) — Short music is PICKED not random (pick-short-music skill): analyze the mix tracklist for the ad-worthy track + beat-aligned hook; music drives length/loop/vibe; 4K is the LAST step on the finished Short only

## Video, YouTube & brand
- [Video stage: art + compile](video-stage-art-and-compile.md) — art.py + video.py (ffmpeg mix, crossfade); defaults 4K + H.265 (YouTube tiers audio by resolution)
- [Video must be static — no effects](video-static-only.md) — full mix videos are always static (no zoom/EQ/overlays); effects are Shorts-only
- [YouTube upload pipeline](youtube-upload-pipeline.md) — youtube_upload.py OAuth2 + 15min unverified cap; thumbnail NATIVE/4K JPEG (never downscale to 720); upload-scope can't edit an existing video's title/desc
- [YouTube title + description guidelines](youtube-title-description-guidelines.md) — title = `<Girl>'s Mix | <Genres> | Vol N`; description must follow _blurb_system (tight 2-3 sentences, "It's Mira" self-intro, one mid emoji, no poetry)
- [Video always H.265](video-always-h265.md) — every shipped video (mix + Shorts) encodes HEVC, never H.264; ffprobe before shipping
- [Channel brand identity](channel-brand-identity.md) — "SUB WAVE TRACKS" / @subwavetracks; branding.py avatar+banner; AI disclaimer removed; Ko-fi page
- [Music distribution identity](music-distribution-identity.md) — paid stream: Bandcamp + distributor, album/mix + link in YT desc; artist=SUB WAVE TRACKS, songwriter=Eli Usupov (passport spelling, match ACUM/bank/tax), ℗ SUB WAVE TRACKS; release_meta.py emits the manifest
