"""Channel pipeline orchestrator — three modes (all detached Task-Scheduler jobs).

DEFAULT MODE = `prepare` (pick-your-own volume, 2026-06-19): the channel now generates a POOL
of candidates and the user hand-picks the tracklist:

  prepare   run_full_generation.py --engine ace15 --takes 4  -> 24 candidates (6 ENABLED
            profiles x 4 takes — pendulum is `disabled: true`, benched; no effects; the LAST 2 takes
            of each profile SING, so 12 instrumental + 12 sung-vocal, each at the profile's own
            lora.scale; ALL kept, kind logged to qc_report.md) + builds
            the cover image, then leaves an empty <session>/tracklist/ folder and STOPS. The user
            copies the keepers into tracklist/.
  assemble  reads <session>/tracklist/ (.flac + legacy .wav — the user's picks) + the prepared cover ->
            master -> frame, then STOPS (the shared _finish stages). The shipping mix video is
            built by the compose-video path, NOT here (CLAUDE.md); --still-video opts into the old
            plain-still video.py compile + metadata + upload for experiments.
  remix     the older one-URL "inspiration" flow (below): one source song -> N variations.

  $ ...run_full_flow.py --mode prepare --volume 5 --cover-prompt "<agent-written prompt>"
  # ...pick tracks into output/<ts>/tracklist/, then:
  $ ...run_full_flow.py --mode assemble --session output/<ts> --volume 5 --privacy private

--- remix mode (ONE input song -> a private YouTube upload) chains every stage behind one command:

  1. GENERATE  - src/music_channel/remix.py inspiration mode (.venv-baker): analyze the input
                 song's style and generate original DnB tracks (new audio + fresh lyrics,
                 copyright-safe), master + Audiobox-score each. Keep the best --tracks.
  2. NAME      - stage the kept takes as liquid_dnb_<seed>_master.wav and title them with
                 name_tracks.py -> "<Title> [liquid_dnb_<seed>].wav" (the form the cover/
                 metadata stages parse). They're tagged liquid_dnb (the north-star liquid
                 profile they're derived from) only as a METADATA source -- it carries the
                 title template, moods/themes and hashtags the baked remix profile lacks;
                 the audio is the original inspired output.
  3. COVER     - build_cover (inline): renders --cover-prompt (written by the DRIVING AGENT,
                 CLAUDE.md: no local text LLM) through gen_image.py -> candidate.png.
  4. FRAME     - cover_art.py --art <candidate>: wrap it in the retro box-art frame with
                 this volume's tracklist; the frame's accents are derived from the candidate
                 image's own palette (adaptive, see cover_art.palette_from_image).
  5. VIDEO     - STOPS here by default: the mix video is the compose-video path's job (CLAUDE.md
                 forbids video.py for a shipping mix). --still-video compiles the plain-still
                 video.py 3840x2160 MP4 + tracklist sidecar instead (experiments only) and
                 continues through 6-7.
  6. METADATA  - metadata.py: title/description/tags -> <mp4>.youtube.md.  (--still-video only)
  7. UPLOAD    - youtube_upload.py --privacy private (skipped + logged if token.json is
                 missing/expired, so the headless task never blocks on a browser consent).

Detached for the SAME reason as gen_image.py: if an LM Studio model happens to be resident,
the generation stages must UNLOAD it (which kills the calling session) while the job-object
sandbox kills attached subprocesses. So the whole flow hands off
to one detached Windows Task Scheduler task that snapshots/restores the loaded model(s), logs
to output/full_flow_logs/<task>.log, and self-deletes. The dispatching call returns at once.

Usage:
  D:/ai-music/.venv/Scripts/python.exe src/music_channel/run_full_flow.py \
      --url "https://www.youtube.com/watch?v=XXXX" --tracks 2 --volume 0 --privacy private \
      --cover-prompt "<the cover prompt the AGENT wrote -- required for prepare/remix>"

  # internal -- invoked BY the scheduled task, do not call directly:
  run_full_flow.py --params-file <json>
"""
import argparse
import datetime
import json
import random
import re
import shutil
import subprocess
import sys
import threading
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from music_channel.gen_image import loaded_models  # noqa: E402
from music_channel.session import audio_files  # noqa: E402

LMS = r"C:\Users\elius\.lmstudio\bin\lms.exe"
PYTHON = r"D:\ai-music\.venv\Scripts\python.exe"      # .venv: master/quality/cover/video/meta/upload
PY_BAKER = r"D:\ai-music\.venv-baker\Scripts\python.exe"  # remix inspiration generator (CLAP venv)
SELF = Path(__file__).resolve()
REPO_ROOT = SELF.parents[2]
LOG_DIR = REPO_ROOT / "output" / "full_flow_logs"
SESSIONS = REPO_ROOT / "output"
GENRES = REPO_ROOT / "config" / "genres"
TOKEN_FILE = REPO_ROOT / "token.json"
META_PROFILE = "liquid_dnb"   # metadata source for the inspired tracks (see module docstring)
UPLOAD_SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]
COVER_W, COVER_H = 1216, 896   # cover aspect, mirrors art.py's --cover (importing art.py pulls torch)
DEFAULT_TAKES = 4   # prepare mode: takes per profile (6 default profiles x 4 = 24 candidates; pendulum benched)

_WROTE_MD = re.compile(r"\[remix\] wrote (.+\.md)\s*$")


def _run(cmd: list, emit, timeout: int) -> subprocess.CompletedProcess:
    """Shell out to a pipeline stage, streaming stdout+stderr line-by-line to the log."""
    emit("$ " + " ".join(str(c) for c in cmd))
    proc = subprocess.Popen(cmd, cwd=REPO_ROOT, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, encoding="utf-8", errors="replace")
    lines: list[str] = []

    def _read() -> None:
        for line in proc.stdout:
            line = line.rstrip("\n")
            emit(line)
            lines.append(line)

    t = threading.Thread(target=_read, daemon=True)
    t.start()
    try:
        proc.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait()
        emit("TIMEOUT")
    t.join(timeout=5)
    return subprocess.CompletedProcess(cmd, proc.returncode or 0, "\n".join(lines), "")


def pick_title(volume: int) -> str:
    """A short, deterministic mix title for the frame's big rotated slot (the 'VOL. NN'
    panel shows the number separately, so this is just an evocative theme word)."""
    try:
        cfg = yaml.safe_load((GENRES / f"{META_PROFILE}.yaml").read_text(encoding="utf-8")) or {}
        themes = cfg.get("themes") or ["Night Drive"]
    except OSError:
        themes = ["Night Drive"]
    return random.Random(volume).choice(themes)


def _slug(s: str) -> str:
    """lowercase, alphanumeric-only token for a folder name ('Vaporware' -> 'vaporware')."""
    return re.sub(r"[^a-z0-9]+", "", s.lower())


def _session_name(args) -> str:
    """Folder name for a fresh (prepare/remix) session. With --character AND --genre it is the
    informative '<girl>_vol<n>_<genre>' (e.g. 'mira_vol1_vaporware'); otherwise a timestamp.
    (assemble doesn't use this — it reuses an existing --session dir.)"""
    if args.character and args.genre:
        return f"{_slug(args.character)}_vol{args.volume}_{_slug(args.genre)}"
    return datetime.datetime.now().strftime("%Y%m%d_%H%M%S")


def token_ok(emit) -> bool:
    """Non-interactively check token.json is present and refreshable (NEVER opens a browser).
    Refreshes + persists it if expired, so the youtube_upload.py subprocess reuses a fresh
    token. Returns False (skip upload) on anything that would need a fresh consent."""
    if not TOKEN_FILE.exists():
        return False
    try:
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
        creds = Credentials.from_authorized_user_file(str(TOKEN_FILE), UPLOAD_SCOPES)
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
            TOKEN_FILE.write_text(creds.to_json(), encoding="utf-8")
        return bool(creds and creds.valid)
    except Exception as e:  # noqa: BLE001  expired refresh token, revoked grant, etc.
        emit(f"[full_flow] token check failed ({e})")
        return False


# ----------------------------------------------------------------------------- cover still


def restore_models(restore: list[str], emit=print) -> None:
    """Reload whatever LM Studio model(s) were loaded at dispatch -- the same courtesy contract
    as gen_image.py, so the user's chat session resumes. A no-op when nothing was loaded (the
    normal case: the pipeline uses no local text LLM)."""
    for m in restore:
        emit(f"=== restoring {m} ===")
        try:
            subprocess.run([LMS, "load", m, "--gpu", "max", "-y"],
                           capture_output=True, encoding="utf-8",
                           errors="replace", timeout=300)
        except (OSError, subprocess.SubprocessError) as e:
            emit(f"WARNING: could not restore {m} ({e})")


def build_cover(out_dir: Path, prompt: str, emit, character: str | None = None) -> Path | None:
    """Render the volume's cover still from the AGENT-WRITTEN prompt and return candidate.png.

    The prompt comes from the caller (CLAUDE.md: text is written by the agent, there is no local
    text LLM) and the render dispatches through gen_image.py, the mandated image entry point.
    It's invoked in `--params-file` mode -- the SAME code path the detached task runs (unload ->
    ensure_gpu_free -> art.py -> reload), just synchronously, since we're already inside our own
    detached task and can't wait on a nested scheduled one.

    ONE candidate, no automatic pick: choosing between renders is a judgement call and belongs to
    the image-validator agent / character-scenarios pool (see .claude/README.md Lane A), not to an
    unattended flow. `--character` renders her on her locked recipe via the wai engine."""
    if not prompt:   # a params file written before --cover-prompt existed, or an empty one
        emit('FAILED: no cover prompt — rerun with --cover-prompt "..." (the agent writes it)')
        return None
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "prompt.txt").write_text(prompt + "\n", encoding="utf-8")
    candidate = out_dir / "candidate.png"
    params_path = out_dir / "gen_image_params.json"
    params_path.write_text(json.dumps({
        "jobs": [{"prompt": prompt, "out": str(candidate), "seed": None}],
        "task_name": None, "log": str(out_dir / "gen_image.log"),
        "engine": "wai" if character else "sdxl",
        "character": character, "render_res": f"{COVER_W}x{COVER_H}",
    }), encoding="utf-8")

    emit(f"cover prompt: {prompt}")
    _run([PYTHON, "src/music_channel/gen_image.py", "--params-file", str(params_path)],
         emit, timeout=3600)
    if not candidate.exists():
        emit("FAILED: cover image")
        return None
    return candidate


# --------------------------------------------------------------------------- shared finish


def _finish(named: list[str], candidate: Path, out_dir: Path, volume: int,
            params: dict, emit) -> Path | None:
    """Frame, then (only with --still-video) video -> metadata -> upload, from a list of named
    track wavs + a cover candidate image. Shared by the remix flow (run_flow) and the assemble
    phase (run_assemble) so the two can't drift apart. Returns the frame when it stops there."""
    videos_dir = out_dir / "videos"
    slug = f"SubWaveTracks_Vol{volume}"
    frame = videos_dir / f"{slug}_cover.png"
    mix_name = pick_title(volume)   # the "mix name" — shared by the cover's big title and the YT title

    emit("=== compose cover ===")
    # The cover IS the full girl image (she's the brand) — no frame in the flow. 'crt' lays CRT
    # scanlines over the whole image (vaporwave). The win98/boxart/vaporwave frames stay available
    # in cover_art.py for manual use; the flow just doesn't reach for them.
    style = params.get("cover_style", "plain")
    if style == "crt":
        style_args = ["--style", "plain", "--crt"]
    elif style == "win98":
        style_args = ["--style", style, "--flair", "auto"]  # auto-picks fits-the-image preset
    else:
        style_args = ["--style", style]
    r = _run([PYTHON, "src/music_channel/cover_art.py", "--art", str(candidate),
              "--title", mix_name, "--volume", str(volume), *style_args,
              "--out", str(frame), *named], emit, timeout=900)
    if r.returncode != 0 or not frame.exists():
        emit("FAILED: cover frame")
        return None

    mp4 = videos_dir / f"{slug}.mp4"
    # HARD RULE (CLAUDE.md, user 2026-06-28): the SHIPPING mix video is built by the compose-video
    # path (agent-driven: QC'd Wan idle loop -> 60 fps -> Real-ESRGAN 4K -> loop to length), never by
    # video.py's plain still. That path needs human/agent QC gates, so it can't run from this
    # unattended flow — the flow therefore STOPS at the cover and hands off. `--still-video` opts
    # into the plain-still compile, which compile-video/SKILL.md allows for "one-off experiments or
    # volumes that deliberately have no animation", and then finishes metadata + upload as before.
    if not params.get("still_video"):
        emit("=== video: STOPPING before compile — mix videos are built by compose-video §A ===")
        emit(f"  mastered tracks: {out_dir / 'tracklist'}")
        emit(f"  cover:           {frame}")
        emit("  >> build the video with the compose-video skill / video-compositor agent, then run")
        emit(f'     {PYTHON} src/music_channel/metadata.py --out "{mp4}" --volume {volume} ...')
        emit("  >> plain-still experiment build instead: re-run with --still-video")
        return frame
    emit("=== compile video (--still-video: plain still, EXPERIMENT path, not the shipping build) ===")
    _run([PYTHON, "src/music_channel/video.py", "--image", str(frame), "--out", str(mp4), *named],
         emit, timeout=3600)
    if not mp4.exists():
        emit("FAILED: video compile")
        return None

    emit("=== youtube metadata ===")
    # The girls are the brand: if a cover girl fronts this volume, her tags (#mira #mirasmix) lead.
    char_args = ["--character", params["character"]] if params.get("character") else []
    _run([PYTHON, "src/music_channel/metadata.py", "--out", str(mp4),
          "--volume", str(volume), "--title-theme", mix_name, *char_args, *named], emit, timeout=1800)
    if not mp4.with_suffix(".youtube.md").exists():
        emit("WARNING: metadata sidecar missing (upload would have no title/description)")

    if params.get("no_upload"):
        emit("=== upload skipped (--no-upload) ===")
    elif not token_ok(emit):
        emit(f"=== upload SKIPPED: {TOKEN_FILE.name} missing/expired -> run manually: ===")
        emit(f'  {PYTHON} src/music_channel/youtube_upload.py --video "{mp4}" '
             f'--privacy {params["privacy"]}')
    else:
        emit(f"=== upload (privacy={params['privacy']}) ===")
        # Always set the framed cover as the custom thumbnail (youtube_upload downscales it to a
        # compliant 1280x720 PNG). YouTube never samples frame 0, so without this it auto-picks a
        # mid-video frame.
        _run([PYTHON, "src/music_channel/youtube_upload.py", "--video", str(mp4),
              "--privacy", params["privacy"], "--thumbnail", str(frame)], emit, timeout=7200)

    emit(f"=== DONE -> {mp4} ===")
    return mp4


# --------------------------------------------------------------------------- the flow


def run_flow(params: dict, out_dir: Path, emit) -> Path | None:
    keep = params["tracks"]
    gen = params.get("gen_tracks") or (keep + 2)
    volume = params["volume"]

    # STAGE 1 -- generate inspired tracks (original audio, new lyrics) + master + score.
    # --reuse-report skips regeneration and uses an existing remix report (debug/resume).
    reuse = params.get("reuse_report")
    if reuse:
        emit(f"=== stage 1: REUSING existing remix report {reuse} ===")
        report_md = reuse
    else:
        emit(f"=== stage 1: generate {gen} inspired tracks from {params['url']} ===")
        remix_cmd = [PY_BAKER, "src/music_channel/remix.py", "--url", params["url"],
                     "--tracks", str(gen)]
        if params.get("cover_strength") is not None:
            remix_cmd += ["--cover-strength", str(params["cover_strength"])]
        r = _run(remix_cmd, emit, timeout=3600 * 5)
        report_md = next((m.group(1).strip() for ln in r.stdout.splitlines()
                          if (m := _WROTE_MD.search(ln))), None)
    if not report_md:
        emit("FAILED: remix wrote no report")
        return None
    takes = json.loads(Path(report_md).with_suffix(".json").read_text(encoding="utf-8")).get("takes", [])
    takes = [t for t in takes if Path(t["path"]).exists()]
    if not takes:
        emit("FAILED: remix produced no usable takes")
        return None
    takes.sort(key=lambda t: (t["score"].get("passed", False), t["score"].get("rank_score", -1)),
               reverse=True)
    chosen = takes[:keep]
    emit(f"chosen {len(chosen)} of {len(takes)} take(s): " + ", ".join(t["file"] for t in chosen))

    # STAGE 2 -- stage as liquid_dnb_<seed>_master.wav, then name -> "<Title> [liquid_dnb_<seed>].wav"
    tracks_dir = out_dir / "tracks"
    tracks_dir.mkdir(parents=True, exist_ok=True)
    for t in chosen:
        ext = Path(t["path"]).suffix or ".flac"   # keep src fmt (flac new / wav legacy)
        shutil.copyfile(t["path"], tracks_dir / f"{META_PROFILE}_{t['seed']}_master{ext}")
    emit("=== stage 2: name tracks ===")
    _run([PYTHON, "src/music_channel/name_tracks.py", str(tracks_dir)], emit, timeout=1800)
    # Preserve the `chosen` order (the report's running order) instead of alphabetizing by
    # the AI-generated title: name_tracks renames to "<Title> [liquid_dnb_<seed>].wav", so
    # map seed -> final path and emit in chosen order. (sorted(glob) would reorder by title.)
    by_seed: dict[str, Path] = {}
    for p in audio_files(tracks_dir):
        m = re.search(r"\[.+_(\d+)\]\.(?:wav|flac)$", p.name)
        if m:
            by_seed[m.group(1)] = p
    named = [str(by_seed[str(t["seed"])]) for t in chosen if str(t["seed"]) in by_seed]
    if not named:
        emit("FAILED: naming produced no tracks")
        return None
    emit(f"tracks: {[Path(p).name for p in named]}")

    # STAGE 3 -- cover still (inline: the agent's --cover-prompt rendered via gen_image.py)
    emit("=== stage 3: cover image ===")
    candidate = build_cover(out_dir / "cover", params.get("cover_prompt"), emit,
                            params.get("character"))
    if not candidate:
        return None

    # STAGE 4-7 -- frame -> video -> metadata -> upload (shared with the assemble phase)
    return _finish(named, candidate, out_dir, volume, params, emit)


# ----------------------------------------------------------- prepare / assemble (pick-your-own)


def run_prepare(params: dict, out_dir: Path, emit) -> Path | None:
    """PREPARE phase (profile-based, pick-your-own volume): generate 4 takes of every ENABLED profile
    (= 24 candidates, all kept — pendulum is benched via `disabled: true`) — the last 2 takes of each
    profile SING, so 6 profiles yields 12 instrumental + 12 sung-vocal (each at the profile's own
    lora.scale) — build the cover image, and
    leave an empty `tracklist/` folder for the user to drop their chosen tracks into. Everything
    EXCEPT the final tracklist (the user's manual choice) is prepared here; run_assemble finishes it."""
    volume = params["volume"]
    takes = params.get("takes") or DEFAULT_TAKES

    # STAGE 1 -- generate N takes per profile, KEEP ALL (--takes), no effects. The last 2 takes of
    # each profile are VOCAL takes: 12 instrumental + 12 sung-vocal (each at the profile's own lora.scale). qc_report
    # logs every take and tags kind (instr/vocal). Lands in <session>/candidates/ace15/.
    cand_dir = out_dir / "candidates"
    emit(f"=== stage 1: generate {takes} takes/profile (keep all, no score) -> {cand_dir} ===")
    # --no-score: the user picks the tracklist by ear, so the Audiobox PQ/CE pass gates
    # nothing here and was wasted compute (qc_report still lists each candidate + kind).
    _run([PYTHON, "src/music_channel/run_full_generation.py",
          "--engine", "ace15", "--takes", str(takes), "--no-score", "--out-dir", str(cand_dir)],
         emit, timeout=3600 * 6)
    ace_dir = cand_dir / "ace15"
    cands = audio_files(ace_dir) if ace_dir.exists() else []
    if not cands:
        emit("FAILED: generation produced no candidate tracks")
        return None
    emit(f"generated {len(cands)} candidate track(s) in {ace_dir}")

    # STAGE 2 -- cover image (independent of the tracklist, so it's prepared now)
    emit("=== stage 2: cover image ===")
    candidate = build_cover(out_dir / "cover", params.get("cover_prompt"), emit,
                            params.get("character"))
    if not candidate:
        return None

    # STAGE 3 -- the empty tracklist folder + a manifest the assemble phase reads back
    tracklist = out_dir / "tracklist"
    tracklist.mkdir(parents=True, exist_ok=True)
    (out_dir / "prepare.json").write_text(json.dumps(
        {"cover": str(candidate), "volume": volume, "candidates": str(ace_dir)}), encoding="utf-8")

    emit("")
    emit("=== PREPARE DONE — your turn ===")
    emit(f"  {len(cands)} candidates:  {ace_dir}  (12 instrumental + 12 vocal; see kind in qc_report)")
    emit(f"  scores:              {cand_dir / 'qc_report.md'}")
    emit(f"  cover:               {candidate}")
    emit(f"  >> COPY the tracks you want into:  {tracklist}")
    emit("  >> (optional) prefix filenames '01 ', '02 ', ... to set a custom running order")
    emit("  >> then run:")
    emit(f'     {PYTHON} src/music_channel/run_full_flow.py --mode assemble '
         f'--session "{out_dir}" --volume {volume} --privacy {params["privacy"]}')
    return out_dir


MASTERING_SCRIPTS = REPO_ROOT / "Mastering" / "scripts"


def _genre_from_folder(name: str) -> str | None:
    """'<girl>_vol<n>_<genre>' -> '<genre>' (the assemble folder encodes it)."""
    i = name.find("_vol")
    if i < 0:
        return None
    rest = name[i + 4:]; j = rest.find("_")
    return rest[j + 1:] if j >= 0 else None


def master_tracklist_inplace(tracklist: Path, emit, genre=None) -> None:
    """MANDATORY pre-video master (de-resonance + measured tone + -12 LUFS leveling), replacing each
    track in tracklist/ in place. Idempotent via a `.mastered` sentinel so re-running assemble can't
    double-process. See master_tracklist.py + docs/MASTERING_PLAYBOOK.md.

    B1 macro-dynamics (dynamics_expand) is REMOVED (2026-07-03): its envelope-percentile downward
    expansion can't tell a musical build from a low section, so it flattened builds and pumped the
    level (broke 9/16 techno masters). Real macro-dynamics come from the arrangement + not over-limiting,
    not from a post-hoc envelope ride. See docs/MASTERING_PLAYBOOK.md."""
    sentinel = tracklist / ".mastered"
    if sentinel.exists():
        emit("=== master: tracklist already mastered (.mastered present) — skipping ===")
        return
    cmd = [PYTHON, "src/music_channel/master_tracklist.py", "--src", str(tracklist), "--out", str(tracklist)]
    emit("=== master: de-resonance + tone + -12 LUFS, in place ===")
    r = _run(cmd, emit, timeout=3600)
    if r.returncode != 0:
        emit("WARNING: master step returned nonzero — building video from tracks as-is")
        return
    sentinel.write_text("mastered by master_tracklist.py\n", encoding="utf-8")


def run_assemble(params: dict, out_dir: Path, emit) -> Path | None:
    """ASSEMBLE phase: take the tracks the user copied into <session>/tracklist/ and finish the
    volume — master -> frame — reusing the cover built in PREPARE. The video itself is built by
    the compose-video path (CLAUDE.md); --still-video restores the old video -> metadata -> upload
    tail on video.py's plain still (experiments / deliberately un-animated volumes only)."""
    prep_path = out_dir / "prepare.json"
    if not prep_path.exists():
        emit(f"FAILED: {prep_path} not found — run --mode prepare on this session first")
        return None
    prep = json.loads(prep_path.read_text(encoding="utf-8"))
    volume = params.get("volume")
    if volume is None:
        volume = prep.get("volume", 0)

    # Running order = filename sort. To impose a CUSTOM (non-alphabetical) order, prefix the
    # files with a 2-digit number ("01 sunbeam [...].wav", "02 cascade [...].wav", ...): sorted()
    # then plays them in that order, and video.py/metadata.py's _title strips the "NN " prefix so
    # the displayed/spoken titles stay clean. Without prefixes it falls back to alphabetical.
    tracklist = out_dir / "tracklist"
    named = [str(p) for p in audio_files(tracklist)]
    if not named:
        emit(f"FAILED: no audio files in {tracklist} — copy your chosen tracks there first")
        return None
    emit(f"=== assembling {len(named)} selected track(s) (order = filename, NN-prefix aware) ===")
    for n in named:
        emit(f"  {Path(n).name}")

    genre = params.get("genre") or prep.get("genre") or _genre_from_folder(out_dir.name)
    master_tracklist_inplace(tracklist, emit, genre)

    candidate = Path(prep["cover"])
    if not candidate.exists():
        emit(f"FAILED: cover image {candidate} from prepare.json is missing")
        return None
    return _finish(named, candidate, out_dir, volume, params, emit)


# ----------------------------------------------------------------------------- dispatch


def dispatch(args) -> None:
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    task_name = f"FullFlow_{ts}"
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    params_path = LOG_DIR / f"{task_name}.json"
    log_path = LOG_DIR / f"{task_name}.log"
    # assemble reuses an EXISTING session dir; prepare/remix create a fresh one (informative
    # <girl>_vol<n>_<genre> when --character + --genre given, else timestamp).
    out_dir = Path(args.session).resolve() if args.mode == "assemble" else (SESSIONS / _session_name(args))

    params = {"mode": args.mode,
              "url": args.url, "tracks": args.tracks, "gen_tracks": args.gen_tracks,
              "takes": args.takes, "volume": args.volume, "privacy": args.privacy,
              "no_upload": args.no_upload, "still_video": args.still_video,
              "reuse_report": args.reuse_report,
              "cover_strength": args.cover_strength, "character": args.character,
              "cover_style": args.cover_style, "cover_prompt": args.cover_prompt,
              "out_dir": str(out_dir.resolve()), "task_name": task_name,
              "log": str(log_path), "restore_models": loaded_models()}
    params_path.write_text(json.dumps(params), encoding="utf-8")

    tr = f'"{PYTHON}" "{SELF}" --params-file "{params_path}"'
    subprocess.run(["schtasks", "/create", "/tn", task_name, "/tr", tr,
                    "/sc", "once", "/st", "23:59", "/f"],
                   check=True, capture_output=True, text=True)
    subprocess.run(["schtasks", "/run", "/tn", task_name],
                   check=True, capture_output=True, text=True)

    print(f"[full_flow] dispatched detached task {task_name}  (mode={args.mode})")
    if args.mode == "prepare":
        print(f"[full_flow] plan:   {args.takes or DEFAULT_TAKES} takes/profile (keep all) + cover "
              f"|  Vol {args.volume}  ->  then COPY your picks into <session>/tracklist/ and "
              f"run --mode assemble")
    elif args.mode == "assemble":
        print(f"[full_flow] plan:   assemble <session>/tracklist/  |  Vol {args.volume}  |  "
              f"privacy {args.privacy}" + ("  |  upload OFF" if args.no_upload else ""))
    else:
        print(f"[full_flow] input:  {args.url}")
        print(f"[full_flow] plan:   keep {args.tracks} of {args.gen_tracks or args.tracks + 2} "
              f"generated  |  Vol {args.volume}  |  privacy {args.privacy}"
              + ("  |  upload OFF" if args.no_upload else ""))
    if params["restore_models"]:
        print(f"[full_flow] {', '.join(params['restore_models'])} will unload shortly "
              "(restored when the flow finishes)")
    if args.mode != "prepare" and not args.no_upload and not TOKEN_FILE.exists():
        print(f"[full_flow] NOTE: {TOKEN_FILE.name} missing -> upload will be skipped "
              "(the log prints the manual youtube_upload.py command)")
    print(f"[full_flow] log:    {log_path}")
    print(f"[full_flow] output: {out_dir.resolve()}")


def work(params_file: str) -> None:
    params = json.loads(Path(params_file).read_text(encoding="utf-8"))
    out_dir = Path(params["out_dir"])
    out_dir.mkdir(parents=True, exist_ok=True)
    log_path = Path(params["log"])
    log_path.parent.mkdir(parents=True, exist_ok=True)
    restore = params.get("restore_models") or []
    task_name = params.get("task_name")

    with open(log_path, "a", encoding="utf-8") as log:
        def emit(line: str) -> None:
            print(line)
            log.write(line + "\n")
            log.flush()

        # Free the GPU BEFORE any generation: unload whatever LM Studio model(s) were resident
        # at dispatch -- typically the local Claude Code chat model (~15.9 GB) -- so the very
        # first GPU stage (remix/ACE) doesn't OOM/thrash. Each later stage runs sequentially;
        # restore_models in the finally remounts them when the flow ends (same as gen_image.py).
        if restore:
            emit(f"=== freeing GPU: unloading {', '.join(restore)} ===")
            for m in restore:
                subprocess.run([LMS, "unload", m], capture_output=True, text=True)

        try:
            mode = params.get("mode", "remix")
            if mode == "prepare":
                run_prepare(params, out_dir, emit)
            elif mode == "assemble":
                run_assemble(params, out_dir, emit)
            else:
                run_flow(params, out_dir, emit)
        except Exception:
            import traceback
            emit("=== EXCEPTION ===")
            emit(traceback.format_exc())
        finally:
            # free our working model + restore whatever the user's session had loaded at dispatch
            restore_models(restore, emit)
            if task_name:
                subprocess.run(["schtasks", "/delete", "/tn", task_name, "/f"],
                               capture_output=True, text=True)


def run_foreground(args) -> None:
    """Run the whole flow IN THIS PROCESS (no Task Scheduler) with live logging -- for testing
    and for environments where the caller isn't the local LM-Studio-backed session. Same
    work()/run_flow code path the detached task uses, just synchronous + visible."""
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    out_dir = Path(args.session).resolve() if args.mode == "assemble" else (SESSIONS / _session_name(args))
    params = {"mode": args.mode,
              "url": args.url, "tracks": args.tracks, "gen_tracks": args.gen_tracks,
              "takes": args.takes, "volume": args.volume, "privacy": args.privacy,
              "no_upload": args.no_upload, "still_video": args.still_video,
              "reuse_report": args.reuse_report,
              "cover_strength": args.cover_strength, "character": args.character,
              "cover_style": args.cover_style, "cover_prompt": args.cover_prompt,
              "out_dir": str(out_dir.resolve()), "task_name": None,
              "log": str(LOG_DIR / f"FullFlow_fg_{ts}.log"), "restore_models": loaded_models()}
    params_path = LOG_DIR / f"FullFlow_fg_{ts}.json"
    params_path.write_text(json.dumps(params), encoding="utf-8")
    print(f"[full_flow] foreground run; log + console -> {params['log']}")
    work(str(params_path))


def main() -> None:
    ap = argparse.ArgumentParser(description="Run the channel pipeline. Default mode 'prepare' "
                                 "generates candidate tracks + cover for you to pick from; "
                                 "'assemble' finishes the volume from your picks; 'remix' is the "
                                 "older one-URL inspiration flow.")
    ap.add_argument("--mode", choices=["prepare", "assemble", "remix"], default="prepare",
                    help="prepare = generate N takes/profile + cover, then pause for your pick; "
                         "assemble = build the volume from <session>/tracklist/; remix = URL flow")
    ap.add_argument("--session", help="assemble: the prepare session dir (output/<ts>) to finish")
    ap.add_argument("--takes", type=int, default=None,
                    help=f"prepare: takes per profile to generate (default {DEFAULT_TAKES})")
    ap.add_argument("--url", help="remix: YouTube/yt-dlp URL of the input song (inspiration source)")
    ap.add_argument("--tracks", type=int, default=2, help="remix: tracks to KEEP in the volume (default 2)")
    ap.add_argument("--gen-tracks", type=int, default=None, dest="gen_tracks",
                    help="how many to generate before keeping the best --tracks (default: tracks+2)")
    ap.add_argument("--volume", type=int, default=0, help="volume number for title/cover (default 0)")
    ap.add_argument("--privacy", choices=["private", "unlisted", "public"], default="private")
    ap.add_argument("--no-upload", action="store_true", help="stop after metadata; don't upload")
    ap.add_argument("--still-video", action="store_true", dest="still_video",
                    help="EXPERIMENTS ONLY: compile a plain-still video with video.py (+ metadata + "
                         "upload). Default OFF — the shipping mix video is built by the compose-video "
                         "path (CLAUDE.md), so the flow normally stops at the cover.")
    ap.add_argument("--foreground", action="store_true",
                    help="run synchronously in this process with live logging (no Task Scheduler)")
    ap.add_argument("--reuse-report", default=None,
                    help="skip generation; use an existing remix report (.md/.json path) -- debug/resume")
    ap.add_argument("--cover-strength", type=float, default=None, dest="cover_strength",
                    help="pass source audio to ACE as cover reference with this strength (0–1); "
                         "default None = pure text2music inspiration mode")
    ap.add_argument("--character", default=None,
                    help="featured cover girl (e.g. 'mira') — the girls are the brand: her personal "
                         "hashtags (#mira #mirasmix) lead the video's tags. See characters/<name>.md")
    ap.add_argument("--genre", default=None,
                    help="genre label for the session folder name. With --character, prepare/remix "
                         "creates an informative '<girl>_vol<n>_<genre>' folder (e.g. "
                         "'mira_vol1_vaporware') instead of a timestamp. Folder-name only.")
    ap.add_argument("--cover-style", dest="cover_style", default="plain",
                    choices=["plain", "crt", "boxart", "vaporwave", "win98"],
                    help="cover look. Default 'plain' = the full girl image, no frame (she's the "
                         "brand). 'crt' = full image + CRT scanlines (vaporwave). The framed looks "
                         "(boxart/vaporwave/win98) stay available but the flow no longer defaults to "
                         "them.")
    ap.add_argument("--cover-prompt", dest="cover_prompt", default=None,
                    help="prepare/remix: the cover still's image prompt, WRITTEN BY THE DRIVING "
                         "AGENT (there is no local text LLM — CLAUDE.md). Rendered through "
                         "gen_image.py; with --character she renders on her locked recipe. "
                         "Required for prepare/remix; use the craft-image-prompt skill to write it.")
    ap.add_argument("--params-file", help="internal: invoked by the scheduled task")
    args = ap.parse_args()

    if args.params_file:
        work(args.params_file)
        return
    if args.mode == "assemble":
        if not args.session or not Path(args.session).exists():
            sys.exit("--mode assemble needs --session <output/timestamp> (the prepare session dir)")
    else:
        # Checked up front, not at the cover stage: prepare/remix spend hours generating BEFORE
        # the cover, and a missing prompt used to surface only then (as an LLM call that can't run).
        if not args.cover_prompt:
            sys.exit(f"--mode {args.mode} needs --cover-prompt \"...\" (the agent writes it; "
                     "see the craft-image-prompt skill)")
        if args.mode == "remix" and not args.url and not args.reuse_report:
            sys.exit("--mode remix needs --url (or --reuse-report to skip generation)")
    # prepare needs nothing else beyond --volume (defaulted)
    if args.foreground:
        run_foreground(args)
    else:
        dispatch(args)


if __name__ == "__main__":
    main()
