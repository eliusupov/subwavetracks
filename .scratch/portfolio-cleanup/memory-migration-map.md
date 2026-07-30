# Memory migration map

Audit of `memory/` (89 entries + `MEMORY.md` index) — one verdict per file, so tickets 06–11 are
mechanical execution.

**Method:** all 90 frontmatter descriptions read as a first pass; all 89 bodies then read in full by
9 parallel auditors (10 each), each verifying claimed coverage by grepping the real destination
(CLAUDE.md, `docs/`, `.claude/skills`, `.claude/agents`, `characters/`, `cover/`, `lyrics/`,
`config/genres/`, `src/music_channel/`). Reference graph built from a repo-wide `[[id]]` grep.

**Reference reality check** — the ticket says 26 referencing files; the actual count is **22**.
`genre-initiator/tuner/slice_playlist.py:32` is a false positive (`re.sub(r"\[[^\]]*\]", ...)`, not a
wikilink). Referencing files: 5 agents, 11 skills, `CLAUDE.md`, 2 character sheets,
`cover/docs/IDLE_ANIMATION.md`, `docs/FULL_PROCESS.md`, `docs/PROCESS_GAPS.md`,
`docs/SHORTS_PROCESS.md`.

**Verdict tally:** fold-to-doc 47 · already-covered-delete 28 · fold-to-skill 6 · obsolete-delete 4 ·
fold-to-code 2 · fold-to-agent 2 · fold-to-character 1 = **90**.

> **EXECUTED (user call, out of ticket-05 order):** the 28 `already-covered-delete` rows and 3 of the
> 4 `obsolete-delete` rows (36, 79, 82) are **deleted**. Every `[[id]]` that pointed at them was
> repointed to the destination named in its row; self-references were rewritten as prose; the
> `memory/MEMORY.md` index was pruned. Row 47 followed once the user confirmed QWOPUS is dead
> (C6), so **32 entries are gone and `memory/` is now 58 entries + index**.
> Remaining: the 58 `fold-*` rows — these hold tuned values, root causes and citations that die if
> deleted before folding. They are tickets 06–11.

---

## Dangling `[[refs]]` — no such memory file exists

These must be removed (or repointed) by ticket 15, independent of any memory verdict:

| ref | count | note |
|---|---|---|
| `[[render-time-budget]]` | 4 | no memory file — likely renamed into `animation-qc-loop` |
| `[[autonomous-rerender-on-qc-fail]]` | 4 | no memory file — policy reversed 2026-07-02 (no re-rolls) |
| `[[image-gen-1080-hidiffusion]]` | 1 | no memory file |
| `[[salvage-clip]]`, `[[inspect-video]]` | 2, 2 | these are **skills**, not memories — repoint to `.claude/skills/<name>/SKILL.md` |
| `[[name]]` | 1 | literal placeholder in a template |

---

## The map

`refs` = non-memory files containing `[[id]]`. Blank = unreferenced (delete is free).

| # | ID | Verdict | Destination | Referencing files |
|---|---|---|---|---|
| 1 | ace-caption-anti-sameness-pools | fold-to-doc ✅ DONE (08) | `docs/ENGINE_NOTES.md` (pools section: root cause `build_caption` ignores SA3 pools; `ace_flavour_lock`; **fork-inheritance gotcha** — `bpm_pool` overrides `bpm_range` through inheritance, the citypop_mallsoft bug) | — |
| 2 | ace-cot-caption-raw | fold-to-doc ✅ DONE (08) | `docs/ENGINE_NOTES.md` (append code refs `inference.py:805`, `llm_inference.py:1249/1393` + the not-built backlog: Repaint, Lyrics-Alignment-Score) | — |
| 3 | ace-retake-variance | already-covered-delete | covered: `docs/ENGINE_NOTES.md:97-101` "### Keeper variations (`retake_variance`) … `0.0` = identical; `1.0` = full random … Not yet a CLI flag" | — |
| 4 | ace-sft-vocal-settings | fold-to-doc ✅ DONE (08) | `docs/ENGINE_NOTES.md` (rule is at :14; add the evidence — turbo PQ 8.13/CE 7.47 vs SFT ~6.0/~3.7, the `audio_code_35847` red herring, XL-turbo 13.04 GB peak) | — |
| 5 | ace-turbo-shift-dcw-clean | fold-to-doc ✅ DONE (08) | `docs/ENGINE_NOTES.md` (values already at :42-64; add the **NOT adopted** list — latent_shift, LM temp 0.2, CoT-language — so they aren't re-tried) | — |
| 6 | ace15-base-premium-path | fold-to-doc ✅ DONE (08) | `docs/ENGINE_NOTES.md` (:113-131 has the recipe; add upstream citations ACE-Step-1.5 #1220, ComfyUI #12322 + which lever aliens it) | — |
| 7 | ace15-native-stem-extract | fold-to-doc ✅ DONE (08) | `docs/MASTERING_PLAYBOOK.md` (demucs-vs-ACE A/B verdict → why demucs stays the grader/level-seat separator; `TASK_TYPES_TURBO` excludes `extract`) | — |
| 8 | ace15-pt-backend-unparks-vocals | fold-to-code ✅ DONE (10) | `src/music_channel/ace15.py` header comment (mechanism already at :4; add the 90 s-track-in-34 s benchmark + ~9.4 GB auto-download) | — |
| 9 | agent-does-text-when-driving | fold-to-doc ✅ DONE (08) | `docs/FULL_PROCESS.md` (inline the per-task injection-hook table at :89, replacing the bare wikilink) | write-lyrics, youtube-metadata, FULL_PROCESS, PROCESS_GAPS, SHORTS_PROCESS |
| 10 | always-seedless-generation | fold-to-doc ✅ DONE (08) | `docs/FULL_PROCESS.md:88` (inline the *why* + the A/B-test caveat: don't reintroduce `--seed` to control LoRA sweeps) — ⚠ see contradiction C1 | pick-short-music, FULL_PROCESS, SHORTS_PROCESS |
| 11 | animation-principles-reference | already-covered-delete | covered: `docs/ANIMATION_PRINCIPLES.md:41,44,65-68` — this file is a pointer only; repoint the inspect-video ref at the doc | inspect-video |
| 12 | animation-qc-loop | fold-to-doc ✅ DONE (08) | `docs/ANIMATION.md` (budget math at :9-12; add the worked salvage case: `blink2_1` warped lead-in, cutting first 32 frames yielded a keeper) | FULL_PROCESS, SHORTS_PROCESS |
| 13 | ask-before-long-autonomous-detours | fold-to-doc ✅ DONE (08) | `CLAUDE.md` § Behavioral Guidelines — merge with #15 into one bullet ("ask before a rebuild / 1 hr+ GPU run") | — |
| 14 | ask-document-or-automate-on-done | fold-to-doc ✅ DONE (08) | `CLAUDE.md` § Behavioral Guidelines (**gap** — this rule is nowhere in CLAUDE.md today) | — |
| 15 | ask-for-clarification-on-specs | fold-to-doc ✅ DONE (08) | `CLAUDE.md` § Behavioral Guidelines (merge with #13; CLAUDE.md:6 has the generic "ask when unclear", not the sweep/bounds/stop-condition checklist) | — |
| 16 | auto-cover-qc-pipeline | fold-to-doc ✅ DONE (08) | `docs/ENGINE_NOTES.md` (image-gen section) — ⚠ conditional: `src/music_channel/auto_cover.py` **still exists and still imports QWOPUS**, but the brand-focus mandate (girl LoRA covers) has superseded the generic girl+JDM-car flow. **HOLD — see C6:** QWOPUS is confirmed dead, but `run_full_flow.py:68` still imports `build_cover` and calls it at :280/:321, so ticket 18 must settle whether that stage is unused or broken before this history is discarded. | — |
| 17 | autonomous-quality-gate | fold-to-doc ✅ DONE (08) | `docs/ENGINE_NOTES.md` — fold the **narrative only** (why PQ won: PMI inverted on the user's ear, PAM ranked the best take last, FAD uncorrelated; techno vocals dropped because the LoRA is instrumental-trained). **Drop the pq_floor numbers** — ⚠ see C2 | generate-tracks, CLAUDE.md, FULL_PROCESS |
| 18 | avoid-handheld-cup-prop | already-covered-delete | covered: `.claude/agents/scenario-scout.md:97` "Avoid a held cup/mug/glass as the focal prop…" (ported verbatim) | — |
| 19 | background-run-monitoring | fold-to-doc ✅ DONE (08) | `CLAUDE.md` § Environment (**gap** — no monitoring/progress-bar rule exists anywhere; keep the `[████░░░░] 53%` format + the denoise-vs-decode-tail distinction) | FULL_PROCESS, SHORTS_PROCESS |
| 20 | brand-intro-overlay | fold-to-skill ✅ DONE (06) | `.claude/skills/compose-video/SKILL.md:148-164` (mechanics covered; add the **opacity-floor regression guard** — beat must not gate base opacity, floor 0.70 — and the rejected-styles list) | compose-video, CLAUDE.md, FULL_PROCESS |
| 21 | channel-brand-identity | fold-to-doc ✅ DONE (08) | `docs/BRAND.md` (new — name/handle lock, Ko-fi URL, SUBSCRIBE/SUPPORT note text). **Strip the "AI disclaimer removed" section** — ⚠ see C3 | — |
| 22 | character-lora-pipeline | fold-to-character ✅ DONE (09) | `characters/CHARACTER_PLAYBOOK.md` (gotchas already at :15-21; add the bra-size-is-a-non-knob finding — 30 samples indistinguishable). **Do NOT fold its `1.0` scale — Mira is 1.5** (user 2026-07-30, C4 resolved) | compose-video, youtube-metadata |
| 23 | citypop-volume-flow-locked | already-covered-delete | covered: `docs/genres/citypop.md:8-9` "LoRA scale 0.3, lm_temperature 0.4; per-profile lengths…" (verbatim) | — |
| 24 | clean-intermediate-cache | already-covered-delete | covered: `CLAUDE.md` § Housekeeping + `.claude/skills/create-cover-animation/SKILL.md:75-82` (same 2.8 GB→378 MB incident already quoted there) | FULL_PROCESS, SHORTS_PROCESS |
| 25 | clip-to-short-dance-pipeline | fold-to-doc ✅ DONE (08) | `docs/SHORTS_ANIMATION_PLAYBOOK.md` (interpolate-order covered at :114-133; add the **NVENC-pipe-not-PNG-roundtrip RAM-spill root cause** + `BATCH=2` mandatory + density-30 ≈ BM 1.75) | — |
| 26 | compose-heroes-subtle-animatable | fold-to-doc ✅ DONE (08) | `docs/ENGINE_NOTES.md:233-251` (subtle/uncluttered rule covered; add the **subtle ≠ timid** catchy-cover bar + the 2026-06-28 off-shoulder batch failure) | craft-image-prompt, FULL_PROCESS, SHORTS_PROCESS |
| 27 | count-fingers-hard-gate | already-covered-delete | covered: `cover/IMAGE_SELECTION_RUBRIC.md:22-25` — rule *and* the `s2_recordshop_v4_1` incident both already there | animation-validator, image-validator |
| 28 | cover-animation-wan | already-covered-delete | covered: `docs/ANIMATION.md:100-169` (quant frame-ceiling table, PC-freeze fix, turbo retirement — near-verbatim). Before deleting, confirm the wink/wind preset text exists in `.claude/skills/craft-motion-prompt/SKILL.md`; if not, fold that fragment there | compose-video |
| 29 | cover-folder-refactor-deferred | already-covered-delete | covered: `cover/README.md:38-47` "Planned (user-approved, deferred): physically move the cover-specific scripts into cover/scripts/" | — |
| 30 | cover-idle-composite | fold-to-doc ✅ DONE (08) | `cover/docs/IDLE_ANIMATION.md` (add window geometry 160,160 / 2496×1840, blink-rate math 7/min, wink>gaze>blink priority, thumbnail-doesn't-use-frame-0) | video-compositor, compose-video, cover/docs/IDLE_ANIMATION.md |
| 31 | cover-image-selection-loop | fold-to-doc ✅ DONE (08) | `cover/docs/COVER_STILL_FLOW.md` (green-leak negative list + anti-green wardrobe colors + render-1080-hidiffusion→downscale-720 rationale) — ⚠ see C5 | character-scenarios, compose-video, FULL_PROCESS |
| 32 | dont-cover-the-cover-girl | fold-to-skill ✅ DONE (06) | `.claude/skills/create-cover-art/SKILL.md` (one line: never overlay text/scrim on her picture; `_win98_flair` glow draws on the expanded box **outside** the art) | compose-video, FULL_PROCESS |
| 33 | duration-from-structure | fold-to-doc ✅ DONE (08) | `docs/ENGINE_NOTES.md` § Duration — the constants CLAUDE.md omits: `_SEC_PER_LINE`=7 s, `_SEC_PER_BREAK`=18 s, `long_track_sec` (techno/base-DnB 360, Pendulum 330), and the **shallow-yaml-merge gotcha** (a fork must restate the whole `sections:` block) | CLAUDE.md, FULL_PROCESS |
| 34 | feedback_no_duplicate_scripts | already-covered-delete | covered: `CLAUDE.md` § Simplicity/Surgical + ponytail rung 2 ("Already in this codebase? … reuse it") | — |
| 35 | follow-full-process-1to1 | fold-to-doc ✅ DONE (08) | `docs/FULL_PROCESS.md:4` (rule is BINDING there already; append the Nadia Vol 1 regression list as the *why*: master_tracklist instead of auto-master, hand-ordered mix, skipped Kickoff, free-handed scenarios) | — |
| 36 | full-flow-orchestrator | obsolete-delete | describes the **superseded** detached Task-Scheduler snapshot/unmount design; `.claude/skills/full-flow/SKILL.md:118-139` documents the current `--foreground` path and *why* the old one silently failed | — |
| 37 | genre-initiator | fold-to-doc ✅ DONE (08) | `genre-initiator/NEW_GENRE_PLAYBOOK.md` (trainer-CLI gotchas: `--output-dir` required on preprocess-only, wrong-venv, preprocess skips existing tensors; keep the vaporwave validation numbers as a worked example; note `run_full_generation` still has no `--genre` filter) | — |
| 38 | gpu-job-serialization | fold-to-doc ✅ DONE (08) | `docs/ENGINE_NOTES.md` § GPU serialization (mutex path `tempfile.gettempdir()/ai_music_gpu.lock` + `AI_MUSIC_GPU_LOCK`; the **`wmic` returns empty intermittently → use `psutil.process_iter`** fix; batch-a-pool-as-one-call design; the 3-concurrent-`art.py` OOM incident) | FULL_PROCESS, SHORTS_PROCESS |
| 39 | i2v-animation-prompting | fold-to-agent ✅ DONE (07) | `.claude/agents/animation-scout.md` — **residual only** (Q8-best/Q4-no-faster quant finding, TeaCache no-op at ≤20 steps, CFG 6 sweet spot). Carrier-motion, amplitude-floor and shimmer rules are already there near word-for-word (:102-117, :193-212) | craft-motion-prompt, inspect-video, SHORTS_PROCESS |
| 40 | image-gen-model-upgrade | fold-to-doc ✅ DONE (08) | `docs/ENGINE_NOTES.md` § image-gen "Lessons" (fp8+offload root cause = layerwise_casting × cpu_offload shuttling, not steps/CFG; the two-phase generator/upscaler co-residence design and the silent 15.7 GB freeze; the torch/torchvision pin incident + fix command) | — |
| 41 | image-qc-check-character-features | already-covered-delete | covered: `.claude/agents/image-validator.md:34` "identity-hair-color, identity-hair-style, identity-eyes, identity-build/bust" as hard gates | character-scenarios, characters/nadia.md, FULL_PROCESS, SHORTS_PROCESS |
| 42 | instrumental-only-and-effects | fold-to-doc ✅ DONE (08) | `docs/ENGINE_NOTES.md` — current state is in CLAUDE.md; fold **one paragraph** of the reversal chain (0.35→0.403→unified→per-profile; effects on/off same-day) so it isn't re-litigated | — |
| 43 | keep-all-passing-takes | already-covered-delete | covered: `.claude/agents/animation-validator.md:71,73` "Every PASS take is a keeper — ALL of them get handed forward… does NOT mean picking the single best and discarding the rest" (the ticket listed this as a fold anchor; the rule **and** rationale already migrated) | animation-validator |
| 44 | layered-effects-opt-in-applied-last | already-covered-delete | covered: `CLAUDE.md:152-155` "Layered effects are opt-in, not banned… apply it at the documented stage (compose-video step 4c…)" | compose-video, pick-short-music, CLAUDE.md, FULL_PROCESS, SHORTS_PROCESS |
| 45 | liquid-dnb-lora | fold-to-doc ✅ DONE (08) | `docs/ENGINE_NOTES.md` § LoRA history (v1→v2→v3 epoch/loss ladder, dataset provenance, temp 0.4 / cfg 2.6 ear-tuning chain — the yaml keeps only current values) | — |
| 46 | lmstudio-gpu-management | fold-to-doc ✅ DONE (08) | `docs/ENGINE_NOTES.md` § image-gen gotchas — **HOLD, see C6:** with QWOPUS dead the unload/reload dance may be moot, but `gen_image.py` is still the mandated image dispatch; keep the 5 debugged bugs (job-object/schtasks escape hatch, UTF-8 decode crash, hardcoded-model-id staleness, 300 s/1800 s timeout, co-residence freeze at ~15.7 GB) | — |
| 47 | lmstudio-models-and-baker-llm | obsolete-delete | **DELETED 2026-07-30.** A catalog of LM Studio model IDs + the 3-tier qwopus/fallback/gemma chain, for a chain the user confirmed is dead (C6). | — |
| 48 | lyrics-diversity | already-covered-delete | covered: `lyrics/LYRIC_CRAFT.md:262-316` §14 — same 5 levers, same citations (Verbalized Sampling arXiv 2510.01171), referenced by the write-lyrics skill | FULL_PROCESS |
| 49 | mastering-b1-removed | fold-to-doc ✅ DONE (08) | `docs/MASTERING_PLAYBOOK.md:28` (conclusion covered; add the evidence — `nadia_vol1_techno`, 9/16 tracks pumped, the "13 signal" 0:36–1:00 build pinned flat at −12 — so B1 isn't re-proposed) | — |
| 50 | mastering-genre-aware | already-covered-delete | covered: `.claude/agents/auto-master.md:26` "T1 — Resolve genre + reference… (else `detect_genre.py`)" and :360-368 (ref_stats files + n counts) | FULL_PROCESS |
| 51 | mastering-removed-from-pipeline | fold-to-doc ✅ DONE (08) | `docs/MASTERING_PLAYBOOK.md` (residual only: `master.py --light` LIGHT_PRE_CHAIN/LRA=20, and the quality-gate true-peak caveat). Title reads obsolete but the file correctly narrates two eras — **not** a contradiction with CLAUDE.md's mandatory pre-video master | — |
| 52 | mastering-speed-optimizations | fold-to-doc ✅ DONE (08) | `docs/MASTERING_PLAYBOOK.md` perf appendix (daemon 6 s vs 30 s / 1.8 GB vs 10.5 GB, STEM_JOBS 309→209 s, the **loudnorm +2.8 dBTP overshoot root cause**, bit-identical proofs) — agent doc has the *what*, not the *why* | auto-master, FULL_PROCESS |
| 53 | multi-source-volume-workflow | fold-to-skill ✅ DONE (06) | `.claude/skills/full-flow/SKILL.md` (multi-source subsection: `remix --input xN` → combined report → `--reuse-report`; `--cover-strength` halves length + is copyright-unsafe; the alphabetical-sort and UTF-8-stdout bugfixes). **Not documented anywhere today** | — |
| 54 | music-distribution-identity | fold-to-doc ✅ DONE (08) | `docs/DISTRIBUTION.md` (new) — **load-bearing legal/royalty strings** (artist name, songwriter legal name spelling, ACUM PRO, rights line) + the DistroKid lyrics workflow and the vocal-detect miscount finding. Nowhere in the repo today | FULL_PROCESS |
| 55 | music-lora-genre-aware-cut | fold-to-skill ✅ DONE (06) | `.claude/skills/train-music-lora/SKILL.md` — **verified already present, no edit needed**: peak≈45 % window at :23-25/:30, never-energy-max-SUM + the worse-cutter root cause at :16-18/:34-35, `--min-sec`/`--max-sec` megamix rationale at :75-76 | — |
| 56 | music-output-is-flac | already-covered-delete | covered: `CLAUDE.md:99` "Audio is FLAC… readers still accept legacy `.wav`"; the per-file codec logic is self-documenting in `master_tracklist.py:116-117` | — |
| 57 | never-delete-rendered-clips | fold-to-agent ✅ DONE (07) | `.claude/agents/animation-fixer.md:74-76` (rule already there; add a one-line **recurrence** footnote — violated twice, 2026-06 and 2026-07-05, losing diner/bench/cover_idle takes; Wan is seedless so losses are unreproducible) | animation-fixer, animation-validator, video-compositor, compose-video, SHORTS_PROCESS |
| 58 | never-use-c-drive-nvme-only | fold-to-doc ✅ DONE (08) | `docs/PROCESS_GAPS.md` (rule is CLAUDE.md:64; fold the three recurrence root causes — ACE `ProgressMixin._get_project_root()` writing relative to `cwd`, `PIP_CACHE_DIR` documented but never `setx`-persisted, the `quality.py` import-order bug — plus the `du -sh` + `reg query` verification method) | FULL_PROCESS, SHORTS_PROCESS |
| 59 | no-upload-until-user-reviews | already-covered-delete | covered: `docs/FULL_PROCESS.md:86` (the sign-off gate) + `.claude/skills/full-flow/SKILL.md:133` "review before anything goes public" + `CLAUDE.md:218` private-by-default. **10 refs — highest-traffic id; ticket 15 must repoint all of them** | animation-fixer, animation-validator, image-validator, video-compositor, compose-video, FULL_PROCESS, SHORTS_PROCESS |
| 60 | objective-master-grader-loop | fold-to-doc ✅ DONE (09) | `Mastering/STUDIO_MASTER_PLAN.md` appendix — the **calibrated envelope numbers** (bass +14.4 dB, bite ≤3.3, LRA 4.9–18.5, Pendulum stats) and the PQ/CE-inertness proof that got them dropped from the grader 2026-07-03 | — |
| 61 | pendulum-lora | fold-to-doc ✅ DONE (08) | `docs/ENGINE_NOTES.md` — the **single-prompt mode drops the `vocal.voice` block** gotcha (root cause of the Aussie→American accent bug; fix = append accent to `music_prompt`) + the 6.61–7.84 PQ bench record justifying `disabled: true` | — |
| 62 | pick-short-music | already-covered-delete | covered: `.claude/skills/pick-short-music/SKILL.md:3` (ad-worthy track + beat-aligned hook + teaser framing, verbatim) | compose-video, youtube-metadata, PROCESS_GAPS, SHORTS_PROCESS |
| 63 | progressive-techno-genre-staged | fold-to-doc ✅ DONE (08) | `genre-initiator/NEW_GENRE_PLAYBOOK.md` — the **`bpm_floor` = 75 not 120** lesson (the octave-doubling bug on 118–124 BPM tracks) + `build_dataset.py --window-sec` local-files mode. `config/genres/progressive_techno.yaml` keeps only the final scale | — |
| 64 | realism-pass-on-every-animation | already-covered-delete | covered: `.claude/skills/compose-video/SKILL.md:37,42` "ALWAYS run the realism pass — then keep whichever is better (standing rule, user 2026-06-29)… the gate is 'more realistic wins'" | FULL_PROCESS, SHORTS_PROCESS |
| 65 | remix-inspiration-mode | fold-to-skill ✅ DONE (06) | `.claude/skills/remix-songs/SKILL.md:19-24` (rough thresholds covered; add the measured curve — cover-noise 0.05→chroma 0.50, cliff 0.10→0.85, 0.20→0.88, 0.5→0.94 — and inspiration-mode's own 0.564 / PQ 7.93 / CE 7.18) | — |
| 66 | remote-session-reaps-bg-jobs | fold-to-doc ✅ DONE (08) | `docs/ENGINE_NOTES.md` § Running long jobs — merge with #67 into ONE section with an explicit session-type branch. Keep the detached-launch recipe (ps1 launcher, `Start-Process -WindowStyle Hidden`, separate stdout/stderr redirects, PID file, full-path `powershell.exe`) — ⚠ see C7 | — |
| 67 | run-generation-in-session-background | fold-to-doc ✅ DONE (08) | `docs/ENGINE_NOTES.md` § Running long jobs (same merged section) — the **schtasks `/tr` ~261-char truncation** that silently drops the `--params-file` tail, and the hang heuristic (util 80–100 % = healthy; ~0 % util with VRAM pinned = real hang) — ⚠ see C7 | FULL_PROCESS, SHORTS_PROCESS |
| 68 | retro-cover-art-frame | fold-to-doc ✅ DONE (08) | `docs/ENGINE_NOTES.md:268-269` (current state covered; fold the design-iteration *why*: panel-label legibility fix, flex-start tracklist bug, baseline-alignment fix, `RENDER_SCALE=2` rationale, `palette_from_image`). **Drop the Vol 1 "resume here" section** — completed | — |
| 69 | seasonal-alignment | fold-to-doc ✅ DONE (08) | `docs/FULL_PROCESS.md:201,235` — inline the actual rule (check today's date → theme scenario + wardrobe to that season) plus the WAI winter-drift example; the doc currently only backlinks | compose-video, youtube-metadata, FULL_PROCESS, SHORTS_PROCESS |
| 70 | shorts-images-separate-from-cover | already-covered-delete | covered: `.claude/skills/character-scenarios/SKILL.md:61` "scenarios from her habitats + hobbies/work (per her sheet) — but don't limit it to named hobbies"; Mira's hobby list belongs to `characters/mira.md`, not here | compose-video, FULL_PROCESS, SHORTS_PROCESS |
| 71 | shorts-related-video-link | already-covered-delete | covered: `.claude/skills/youtube-upload/SKILL.md:148-149` "API can't set it; end screens/cards don't work on Shorts" (also in caption-character-short, youtube-metadata, SHORTS_PROCESS:161) | youtube-metadata, PROCESS_GAPS, SHORTS_PROCESS |
| 72 | show-prompt-before-generating | fold-to-doc ✅ DONE (08) | `docs/FULL_PROCESS.md:60-64` — inline the rule text and the hand-driven-vs-autonomous scope split (currently reachable only via backlink); keep the `.claude/hooks/log-launch.ps1` audit-substitute pointer | FULL_PROCESS, SHORTS_PROCESS |
| 73 | sixty-fps-and-motion-qc-tools | already-covered-delete | covered: `.claude/skills/compose-video/SKILL.md:96-107` — placement (after loop-QC, before 4K), RIFE 24→60 ×2.5, cap 60, all inlined | FULL_PROCESS, SHORTS_PROCESS |
| 74 | stem-mastering-path | fold-to-doc ✅ DONE (08) | `docs/MASTERING_PLAYBOOK.md` (routing/defaults covered in auto-master.md:256-306; fold the **Phase 5.4 verdict** — stems lose to `--optimize` by 5.9–8.6 pts, gap is loudness-lane only — plus the lossless-reassembly null at ≈−142 dB) | — |
| 75 | studio-master-shape-match-plan | fold-to-doc ✅ DONE (09) | `Mastering/STUDIO_MASTER_PLAN.md` — reconcile: verify the plan doc no longer presents B1 macro-dynamics, the warm live-tuning session, or the multi-metric guardian as **active**; all three were built and reversed | FULL_PROCESS |
| 76 | track-driven-lyrics-and-metadata | already-covered-delete | covered: `lyrics/TRACK_TO_BRIEF.md` + `lyrics/GUIDELINE_PROMPT.md` + `.claude/skills/write-lyrics/SKILL.md` describe the current system; the rest is 2026-06-24 migration bookkeeping | — |
| 77 | two-engine-music-pipeline | already-covered-delete | covered: `CLAUDE.md:16` "SA3 drives instrumentals, ACE-Step 1.5 drives vocals, behind one orchestrator" + the venv table; the YuE/ACE-v1 removal list is dead trivia | — |
| 78 | update-context-files-after-verified-work | fold-to-doc ✅ DONE (08) | `CLAUDE.md` § Behavioral Guidelines (**gap** — grep finds no such rule in CLAUDE.md; keep it distinct from #14: this one is mandatory-after-verified-work, #14 is the closing two-question checkpoint) | FULL_PROCESS, SHORTS_PROCESS |
| 79 | validate-llm-unload-after-lyrics | obsolete-delete | premise dead: `CLAUDE.md:75` "Text is written by the agent… no local text LLM" — there is no lyric-LLM→ACE VRAM handoff left to validate | — |
| 80 | vaporwave-lyrics-are-choppy | already-covered-delete | covered: `lyrics/genres/citypop.md:30-76` "How to write the chop" — looped phrase, chop & stutter, wordless vowel loops, Eccojams blueprint; more detailed than the memory (and correctly named, vaporwave having folded into citypop) | — |
| 81 | video-always-h265 | fold-to-skill ✅ DONE (06) | `.claude/skills/compile-video/SKILL.md` (CLAUDE.md:208 says "4K H.265" but not the exact flags `libx265 -tag:v hvc1 -pix_fmt yuv420p10le` / `hevc_nvenc` for Shorts, the mandatory `ffprobe codec_name=hevc` pre-ship check, or the libx264-for-throwaway-intermediates exception) | compose-video, FULL_PROCESS, SHORTS_PROCESS |
| 82 | video-stage-art-and-compile | obsolete-delete | 2026-06-17 build log for the `art.py` + `video.py` pair that `.claude/skills/compile-video/SKILL.md:12` explicitly forbids ("Always use `build_idle_video.py`, never `video.py`"); its surviving facts live in #40 | — |
| 83 | video-static-only | already-covered-delete | covered: `CLAUDE.md:212` "Full mix videos are STATIC — no zoom, no EQ, no overlays, EXCEPT the standard brand intro" (verbatim, incl. the exception) | video-compositor, compose-video, FULL_PROCESS |
| 84 | vocal-track-names-from-lyrics | fold-to-code ✅ DONE (10) | `src/music_channel/name_tracks.py` docstring near `_resolve_names` — the `=== TITLES ===` marker convention, **why four candidates** (name_registry collision avoidance), the `.lyrictitle` sidecar, and the fixed `{k:(v or FALLBACK_LYRICS)}` clobber bug. Nothing of this is in the code or the skill today | pick-short-music, FULL_PROCESS |
| 85 | wai-clip-token-budget | already-covered-delete | covered: `docs/ENGINE_NOTES.md:253-259` "leaving **~52 tokens** for the `--prompt` arg… `art.py` prints `[art][wai] prompt: N/77 tokens`" | FULL_PROCESS, SHORTS_PROCESS |
| 86 | wai-sfw-negative | fold-to-doc ✅ DONE (08) | `docs/ENGINE_NOTES.md` § WAI — fold the **corrected** version: WAI is NSFW-trained and will render explicit output from tame prompts, and the nudity terms are **not** auto-applied, so brand stills must pass them via `--negative`. ⚠ **do not fold as written** — see C8 | compose-video, characters/mira.md, characters/nadia.md, FULL_PROCESS, SHORTS_PROCESS |
| 87 | win98-now-playing-highlight | already-covered-delete | covered: `.claude/skills/create-cover-art/SKILL.md:124-131` — near-verbatim incl. `cover_art.py:1052` and `bar_h = min(size+28, row_h)` | — |
| 88 | youtube-title-description-guidelines | already-covered-delete | covered: `.claude/skills/youtube-metadata/SKILL.md:28-30` (keyword-first + usecase_pool), :82-88 (varied-opener rule), :118 (locked Mira example) + the CLAUDE.md title-format line | youtube-metadata, FULL_PROCESS, PROCESS_GAPS, SHORTS_PROCESS |
| 89 | youtube-upload-pipeline | fold-to-doc ✅ DONE (08) | `docs/PROCESS_GAPS.md` — **lessons only** (the `wmic`/`tasklist` false-negative that caused a duplicate upload; the 15-min unverified-channel cap found post-upload; the OAuth Test-users gotcha). Mechanics are already 1:1 in `.claude/skills/youtube-upload/SKILL.md:25-140` | FULL_PROCESS |
| 90 | MEMORY.md | obsolete-delete | index only — one-line pointers, no rule content or values of its own; dies with the directory | — |

---

## Contradictions (flagged, not silently resolved)

**C1 — `always-seedless-generation` vs `CLAUDE.md:97`.** The rule is "never pin `--seed` on any
music/image/animation run", but CLAUDE.md's usage line still advertises
`run_full_generation.py … [--seed N]` with no caveat.
*Recommended:* keep the flag (needed for controlled A/B sweeps) and annotate the CLAUDE.md line
"`--seed` for controlled A/B only — production runs are seedless".

**C2 — `autonomous-quality-gate` pq_floor values vs `src/music_channel/quality_gate.py:35-59`.**
Memory says techno 7.85 / liquid_dnb 7.90; the code says **7.95 for both** (updated "user
2026-07-02", one round newer). `CLAUDE.md:108-110` carries the same stale 7.85.
*Recommended:* code is authoritative. Fold only the narrative, drop every number from the memory,
**and fix CLAUDE.md** — a stale floor in an always-loaded file will get acted on.
**RESOLVED 2026-07-30:** CLAUDE.md now says "most genres 7.95, citypop 8.15 — the CODE is
authoritative, not this line", so it can't drift stale again.

**C3 — `channel-brand-identity` vs `CLAUDE.md:219-220`.** The memory records "AI-content disclaimer
removed everywhere" (YouTube policy targets deepfakes, not stylised AI music); CLAUDE.md now says
synthetic-media disclosure **defaults ON** (2026-07-08).
*Recommended:* CLAUDE.md wins — the policy read changed later. Drop the disclaimer section entirely
when folding; keep the name/handle/Ko-fi facts.

**C4 — `character-lora-pipeline` vs `characters/mira.md:214`.** Memory: default LoRA scale lowered to
1.0 (2026-06-28). Sheet: 1.5 (2026-06-29). CLAUDE.md's brand section says Mira renders at 1.0.
*Recommended:* **the character sheet is the single source of truth per CLAUDE.md's own rule.**
**RESOLVED — user 2026-07-30: Mira renders at 1.5.** `characters/mira.md:36` was already correct;
CLAUDE.md:41 has been corrected from 1.0 to 1.5. Row 22 must NOT fold the memory's 1.0.

**C5 — `cover-image-selection-loop` vs `docs/ENGINE_NOTES.md:224-226`.** Pool size: memory says 4
per scenario (2026-06-29, an explicit reduction); ENGINE_NOTES still shows `--count 10`.
*Recommended:* memory is newer — set the doc to 4 when folding.

**C6 — `lmstudio-models-and-baker-llm` vs `CLAUDE.md:75`.** CLAUDE.md states flatly "no local text
LLM", but `src/music_channel/auto_cover.py:49` and `name_tracklist.py:21,43-49` **still import and
call QWOPUS** for the naming pass and vision-judging.
**RESOLVED — user 2026-07-30: QWOPUS is dead.** CLAUDE.md's line stands as written; the *code* is
what's stale. Consequences, in order of confidence:
- Row 47 (`lmstudio-models-and-baker-llm`) is now **`obsolete-delete`** — a catalog of model IDs for
  a chain that no longer runs. **Deleted.**
- Rows 16 and 46 are **NOT** safe to delete yet, despite the decision: `run_full_flow.py:68` still
  imports `auto_cover.build_cover` and CALLS it at :280 and :321, so that cover stage is live code
  that depends on a dead model. Either `run_full_flow.py`'s COVER stage is itself unused (the brand
  flow renders covers via `gen_image.py --character`), or it is **broken at runtime**. Ticket 18 must
  resolve that call graph before either memory goes — they hold the debugging history for the code
  it will be deciding about.
- `metadata.py` is already clean (`--blurb-file`, "No local LLM" at :11); `name_tracklist.py` and
  `lyrics_llm.py` are the other two dead-chain consumers.

**C7 — `run-generation-in-session-background` vs `remote-session-reaps-bg-jobs`.** One says default
to an in-session background job; the other says in the Remote-Control session those get reaped
seconds after launch, so you must detach as an OS process.
*Recommended:* not a real conflict — different session types. Fold both into ONE
`docs/ENGINE_NOTES.md` section that states the branch explicitly (interactive session → in-session
background; remote/headless session → detached `Start-Process`), and keep both root causes.

**C8 — `wai-sfw-negative` vs `src/music_channel/art.py:134-138`.** The memory says a long nudity/
topless negative list is force-applied on every WAI render. The code now force-applies **only**
`NEGATIVE_SFW = "child, loli"`, with a comment stating `nsfw` is deliberately *not* forced (it must
be passed per-render via `--negative`) to stay under the 77-token CLIP cap.
*Recommended:* code is authoritative; the memory misdescribes current safety behaviour, which is the
worst kind of stale (someone trusts it and ships an unsafe brand still). Fold the **corrected**
warning, and ticket 15 must fix the five referencing files — `characters/mira.md`,
`characters/nadia.md`, `compose-video`, `FULL_PROCESS.md`, `SHORTS_PROCESS.md` — rather than just
repointing their links.
**RESOLVED — user 2026-07-30: `nsfw` restored.** `NEGATIVE_SFW = "nsfw, child, loli"` (short by
design — `_fit_negative` front-loads it and trims the TAIL, so a long list would push the
per-character negatives off the cap instead of adding safety; a test now pins this). `mira.md` and
the memory itself have been corrected. Ticket 15 still owes `nadia.md` a check.

---

## Ticket 06 execution note (2026-07-31)

All 6 `fold-to-skill` rows are applied. Ticket 06 also cleared **every** `[[ref]]` under
`.claude/skills/` (its 2nd success criterion), which overlaps ticket 15's repoint work for skills
only — agents, `docs/`, `characters/`, `cover/` and `CLAUDE.md` still hold their wikilinks. Refs were
repointed to the map's destination **file path** (not a wikilink), and where a memory was already
`obsolete-delete`d the claim was rewritten as prose. Resolutions landed as recommended: C2 (the
generate-tracks skill's stale `pq_floor 7.85` replaced with "read `quality_gate.py`, it's
authoritative"), C6 (QWOPUS references in `write-lyrics` / `youtube-metadata` rewritten as
agent-writes-text), C8 (compose-video now states the corrected `NEGATIVE_SFW = "nsfw, child, loli"`
+ pass extra terms via `--negative`), and the reversed no-re-rolls policy replaced the dangling
`[[autonomous-rerender-on-qc-fail]]` in `inspect-video` / `salvage-clip`.

`.claude/skills/author-context/SKILL.md` still has a `## Memories` section teaching how to author
memory entries; its `[[name]]` line was replaced with a link-by-file-path rule, but the section as a
whole is ticket 11's to remove when `memory/` dies.

## Ticket 07 execution note (2026-07-31)

Both `fold-to-agent` rows applied (39 → `animation-scout.md` settings section; 57 → `animation-fixer.md`
§ Housekeeping, now carrying both violation incidents + the archive-don't-rm / ask-before-delete
handling). `.claude/agents/` is wikilink-free apart from `auto-master.md:204`, which is a JSON literal
(`"worst":[[lane,pts_lost],…]`), not a reference — left alone.

Other agent refs were repointed to file paths rather than folded (their content belongs to later
tickets): `never-delete-rendered-clips` in `animation-validator.md` / `video-compositor.md` → prose +
pointer at `animation-fixer.md` § Housekeeping; `cover-idle-composite` → `cover/docs/IDLE_ANIMATION.md`
(row 30's destination, fold still owed by ticket 14); `mastering-speed-optimizations` →
`docs/MASTERING_PLAYBOOK.md` with the headline numbers inlined (row 52's fold still owed).
`image-validator.md` cites no `[[refs]]` today despite the ticket listing it — its rows (27, 41) were
already-covered-delete and were cleared in the earlier delete pass.

## Ticket 08 execution note (2026-07-31)

44 of the 46 `fold-to-doc` rows are applied. **Not applied — ticket 09 owns them:** rows 60 and 75
(destination `Mastering/STUDIO_MASTER_PLAN.md`).

Destinations landed: `docs/ENGINE_NOTES.md` (20 rows, now sectioned: ACE / duration / LoRA history /
quality gates / GPU+long jobs / image-gen / WAI / cover frame), `docs/MASTERING_PLAYBOOK.md` (5),
`docs/FULL_PROCESS.md` (5), `docs/PROCESS_GAPS.md` (2), `docs/ANIMATION.md`,
`docs/SHORTS_ANIMATION_PLAYBOOK.md`, `cover/docs/IDLE_ANIMATION.md`,
`cover/docs/COVER_STILL_FLOW.md`, `genre-initiator/NEW_GENRE_PLAYBOOK.md` (2), `CLAUDE.md` (5
behavioural/environment rules, ~10 lines), plus two new files `docs/BRAND.md` and
`docs/DISTRIBUTION.md`.

**Every `[[wikilink]]` under `docs/`, `cover/`, `genre-initiator/` and `CLAUDE.md` is gone** (~60
cleared, most of them in `FULL_PROCESS.md`). The only surviving `[[` in `docs/` are JSON literals in
the two `docs/improver/auto-master-upgrade/BENCH_LOG*.md` files (`[["loudness",14.0],…]`) — not
references; the bench logs' findings were left intact as the ticket requires.

Contradictions honoured as recommended: C1 (CLAUDE.md's `--seed` line annotated "controlled A/B
only"), C2 (no `pq_floor` numbers folded — points at `quality_gate.py`), C3 (AI-disclaimer section
dropped from `docs/BRAND.md`), C5 (`--count 10` → `--count 4` in ENGINE_NOTES), C7 (rows 66+67 merged
into one session-type-branched section), C8 (corrected `NEGATIVE_SFW = "nsfw, child, loli"` folded).
Rows 16 and 46 were folded as an explicitly-labelled **historical debugging record** with a
dead-QWOPUS-chain note — the HOLD only barred discarding them, and ticket 18 still owns the
`run_full_flow.py` → `auto_cover.build_cover` call graph.

## Ticket 09 execution note (2026-07-31)

Row 22 (`fold-to-character`) folded into `characters/CHARACTER_PLAYBOOK.md`'s gotcha list (bra-size
non-knob finding). Did **not** fold the memory's stale `1.0` default scale, per C4 — Mira stays 1.5.

Rows 60 and 75 (the two `Mastering/STUDIO_MASTER_PLAN.md` rows ticket 08 deferred here) both applied:
row 60 added a new "Appendix — calibrated envelope numbers" section (DnB bass/bite/LRA/crest gates +
the Pendulum-specific envelope + the PQ/CE-inertness proof). Row 75 needed no edit beyond
verification — the plan doc already presents B1 macro-dynamics, the warm live-tuning session, and the
multi-metric guardian as REMOVED (not active) at their respective sections; re-checked line by line,
no stale "active" framing found.

Also cleared two dangling `[[wai-sfw-negative]]` refs under `characters/` (`mira.md:239`,
`nadia.md:307`) that ticket 08's C8 resolution left for "ticket 15" — repointed to
`docs/ENGINE_NOTES.md` § WAI by file path, matching the pattern ticket 08 used elsewhere. No other
`[[` reference remains under `characters/`, `cover/`, or `Mastering/` (verified by grep; only hits
left are binary files whose names happen to contain literal `[[`, not wikilinks).

## Ticket 10 execution note (2026-07-31)

Both `fold-to-code` rows applied, comments/docstrings only — no runtime behaviour touched.
Row 8 → `src/music_channel/ace15.py` module docstring (why `pt` unparked vocals + the
90 s-in-~34 s benchmark + the ~9.4 GB first-run auto-download). Row 84 →
`src/music_channel/name_tracks.py`: `_resolve_names` docstring now says why a LIST of candidates
(registry collisions) and where FOUR comes from, `_title_candidates` carries the
`=== TITLES ===` / `.lyrictitle` sidecar convention and the fixed
`{k: (v or FALLBACK_LYRICS)}` clobber bug.

Import-order criterion: `cache_env.py` already documents "import me FIRST" and why; every import
site already carried a noqa comment except `run_full_generation.py:36`, which now states that
`quality` pulls in transformers so a reorder would cache to C:. `clap_util.py`'s inline guard now
says WHY it is duplicated instead of importing `cache_env` (direct, non-package import from
`Mastering/scripts/detect_genre.py`).

No `[[wikilink]]` exists in any `.py` file — the two `[[` hits
(`genre-initiator/tuner/slice_playlist.py:32`, `src/music_channel/profiles.py:366`) are both
character-class regexes, as the map's reference reality check already noted. Nothing to fix.

The ticket's "likely candidates" list (`never-use-c-drive`, `music-output-is-flac`,
`always-seedless-generation`, `gpu-job-serialization`, `duration-from-structure`, the quality
gates, `no-duplicate-scripts`) is superseded by the map: every one of those rows is
`already-covered-delete` or `fold-to-doc`, all landed by tickets 06–09. Their enforcing sites
(`cache_env.py`, `quality_gate.py`, `profiles.duration_for`, `ace15.generate_one`'s seed comment)
already carry the rule inline.

## Ticket 11 execution note (2026-07-31)

`memory/` is deleted (57 fold-verdict `.md` files + `MEMORY.md`, `git rm`, matches this map's "58
`fold-*` rows + row 90"). Verified before deleting: every row above is `fold-* ✅ DONE`,
`already-covered-delete`, or `obsolete-delete` — no unaccounted-for row existed.

`.claude/skills/author-context/SKILL.md`'s `## Memories` section (left for this ticket by 06) is
removed; its cross-reference-by-file-path rule was kept, folded into the checklist. The frontmatter
description and load-model table's `Memory` row were also stripped of the now-dead artifact type.

`git grep '\[\['` (excluding `.scratch/`, which documents the syntax historically) now returns only
pre-existing false positives already identified by this map's own audit: `auto-master.md:204` and
two `BENCH_LOG*.md` files (JSON numeric-pair literals), `genre_profile.template.yaml` (commented-out
YAML list-of-lists examples), `profiles.py:366` / `slice_playlist.py:32` (regex character classes),
and font/audio binaries whose bytes happen to contain `[[`. No wikilink survives.

`git grep -i 'memory/'` is clean repo-wide. One residual `MEMORY.md` string remains:
`docs/improver/auto-master-upgrade/PHASE_6_docs_cleanup.md:44` — left alone as **out of this
ticket's scope**: it's a completed historical planning doc for a past phase, and the memory path it
names (`C:\Users\elius\.claude\projects\...\memory\`) is Claude Code's own per-user project memory,
not this repo's (now-deleted) `memory/` directory.

`ruff check src tests` and `pytest -q` both pass post-deletion (368 passed, 1 skipped).

## Notes for the fold tickets

- **Destination concentration:** `docs/ENGINE_NOTES.md` receives 22 folds. It is already the engine/
  parameter reference, so this is the right home — but ticket 14 should expect it to need section
  headers (ACE, image-gen, GPU/jobs, LoRA history, duration) rather than a flat append.
- **Two new files** are proposed: `docs/BRAND.md` (row 21) and `docs/DISTRIBUTION.md` (row 54).
  Row 54 is the only entry holding legal/royalty identity strings — it must not be lost.
- **Delete order:** rows with refs cannot be deleted until ticket 15 repoints them. The 28
  `already-covered-delete` rows with no refs (roughly half) can go first, free.
- Everything is recoverable via `git show HEAD:memory/<name>.md`.
