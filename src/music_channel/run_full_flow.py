"""End-to-end channel pipeline from ONE input song -> a private YouTube upload, detached.

Chains every existing stage behind one command:

  1. GENERATE  - profile_baker/remix.py inspiration mode (.venv-baker): analyze the input
                 song's style and generate original DnB tracks (new audio + fresh lyrics,
                 copyright-safe), master + Audiobox-score each. Keep the best --tracks.
  2. NAME      - stage the kept takes as liquid_dnb_<seed>_master.wav and title them with
                 name_tracks.py -> "<Title> [liquid_dnb_<seed>].wav" (the form the cover/
                 metadata stages parse). They're tagged liquid_dnb (the north-star liquid
                 profile they're derived from) only as a METADATA source -- it carries the
                 title template, moods/themes and hashtags the baked remix profile lacks;
                 the audio is the original inspired output.
  3. COVER     - auto_cover.build_cover (inline): QC'd anime-girl + JDM-car still
                 (SDXL x5 -> vision QC -> FLUX img2img x3 -> pick -> upscale winner).
  4. FRAME     - cover_art.py --art <candidate>: wrap it in the retro box-art frame with
                 this volume's tracklist; the frame's accents are derived from the candidate
                 image's own palette (adaptive, see cover_art.palette_from_image).
  5. VIDEO     - video.py: tracks + the frame still -> 2560x1440 MP4 + tracklist sidecar.
  6. METADATA  - metadata.py: title/description/tags -> <mp4>.youtube.md.
  7. UPLOAD    - youtube_upload.py --privacy private (skipped + logged if token.json is
                 missing/expired, so the headless task never blocks on a browser consent).

Detached for the SAME reason as auto_cover.py / gen_image.py: local Claude Code is powered
by the LM Studio model, and the generation/QC stages must UNLOAD it (which kills the calling
session) while the job-object sandbox kills attached subprocesses. So the whole flow hands off
to one detached Windows Task Scheduler task that snapshots/restores the loaded model(s), logs
to output/full_flow_logs/<task>.log, and self-deletes. The dispatching call returns at once.

Usage:
  D:/ai-music/.venv/Scripts/python.exe src/music_channel/run_full_flow.py \
      --url "https://www.youtube.com/watch?v=XXXX" --tracks 2 --volume 0 --privacy private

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
from music_channel.auto_cover import build_cover, loaded_models, restore_models  # noqa: E402
from music_channel.lyrics_llm import unload_model  # noqa: E402

PYTHON = r"D:\ai-music\.venv\Scripts\python.exe"      # .venv: master/quality/cover/video/meta/upload
PY_BAKER = r"D:\ai-music\.venv-baker\Scripts\python.exe"  # remix inspiration generator
SELF = Path(__file__).resolve()
REPO_ROOT = SELF.parents[2]
LOG_DIR = REPO_ROOT / "output" / "full_flow_logs"
SESSIONS = REPO_ROOT / "output"
GENRES = REPO_ROOT / "config" / "genres"
TOKEN_FILE = REPO_ROOT / "token.json"
META_PROFILE = "liquid_dnb"   # metadata source for the inspired tracks (see module docstring)
UPLOAD_SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]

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
        remix_cmd = [PY_BAKER, "profile_baker/remix.py", "--url", params["url"],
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
        shutil.copyfile(t["path"], tracks_dir / f"{META_PROFILE}_{t['seed']}_master.wav")
    emit("=== stage 2: name tracks ===")
    _run([PYTHON, "src/music_channel/name_tracks.py", str(tracks_dir)], emit, timeout=1800)
    # Preserve the `chosen` order (the report's running order) instead of alphabetizing by
    # the AI-generated title: name_tracks renames to "<Title> [liquid_dnb_<seed>].wav", so
    # map seed -> final path and emit in chosen order. (sorted(glob) would reorder by title.)
    by_seed: dict[str, Path] = {}
    for p in tracks_dir.glob("*.wav"):
        m = re.search(r"\[.+_(\d+)\]\.wav$", p.name)
        if m:
            by_seed[m.group(1)] = p
    named = [str(by_seed[str(t["seed"])]) for t in chosen if str(t["seed"]) in by_seed]
    if not named:
        emit("FAILED: naming produced no tracks")
        return None
    emit(f"tracks: {[Path(p).name for p in named]}")

    # STAGE 3 -- cover still (inline: QWOPUS writes the anime/JDM prompt + vision-QCs the renders)
    emit("=== stage 3: cover image ===")
    candidate = build_cover(out_dir / "cover", None, None, emit)
    if not candidate:
        emit("FAILED: cover image")
        return None

    # STAGE 4 -- retro frame, accents derived from the candidate image's palette
    videos_dir = out_dir / "videos"
    slug = f"SubWaveTracks_Vol{volume}"
    frame = videos_dir / f"{slug}_cover.png"
    emit("=== stage 4: compose adaptive cover frame ===")
    r = _run([PYTHON, "src/music_channel/cover_art.py", "--art", str(candidate),
              "--title", pick_title(volume), "--volume", str(volume),
              "--out", str(frame), *named], emit, timeout=900)
    if r.returncode != 0 or not frame.exists():
        emit("FAILED: cover frame")
        return None

    # STAGE 5 -- compile the video
    mp4 = videos_dir / f"{slug}.mp4"
    emit("=== stage 5: compile video ===")
    _run([PYTHON, "src/music_channel/video.py", "--image", str(frame), "--out", str(mp4), *named],
         emit, timeout=3600)
    if not mp4.exists():
        emit("FAILED: video compile")
        return None

    # STAGE 6 -- YouTube metadata sidecar
    emit("=== stage 6: youtube metadata ===")
    _run([PYTHON, "src/music_channel/metadata.py", "--out", str(mp4),
          "--volume", str(volume), *named], emit, timeout=1800)
    if not mp4.with_suffix(".youtube.md").exists():
        emit("WARNING: metadata sidecar missing (upload would have no title/description)")

    # STAGE 7 -- upload (private), or skip-with-instructions if the token needs re-consent
    if params.get("no_upload"):
        emit("=== upload skipped (--no-upload) ===")
    elif not token_ok(emit):
        emit(f"=== upload SKIPPED: {TOKEN_FILE.name} missing/expired -> run manually: ===")
        emit(f'  {PYTHON} src/music_channel/youtube_upload.py --video "{mp4}" '
             f'--privacy {params["privacy"]}')
    else:
        emit(f"=== stage 7: upload (privacy={params['privacy']}) ===")
        _run([PYTHON, "src/music_channel/youtube_upload.py", "--video", str(mp4),
              "--privacy", params["privacy"]], emit, timeout=7200)

    emit(f"=== FLOW DONE -> {mp4} ===")
    return mp4


# ----------------------------------------------------------------------------- dispatch


def dispatch(args) -> None:
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    task_name = f"FullFlow_{ts}"
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    params_path = LOG_DIR / f"{task_name}.json"
    log_path = LOG_DIR / f"{task_name}.log"
    out_dir = SESSIONS / ts

    params = {"url": args.url, "tracks": args.tracks, "gen_tracks": args.gen_tracks,
              "volume": args.volume, "privacy": args.privacy, "no_upload": args.no_upload,
              "reuse_report": args.reuse_report, "cover_strength": args.cover_strength,
              "out_dir": str(out_dir.resolve()), "task_name": task_name,
              "log": str(log_path), "restore_models": loaded_models()}
    params_path.write_text(json.dumps(params), encoding="utf-8")

    tr = f'"{PYTHON}" "{SELF}" --params-file "{params_path}"'
    subprocess.run(["schtasks", "/create", "/tn", task_name, "/tr", tr,
                    "/sc", "once", "/st", "23:59", "/f"],
                   check=True, capture_output=True, text=True)
    subprocess.run(["schtasks", "/run", "/tn", task_name],
                   check=True, capture_output=True, text=True)

    print(f"[full_flow] dispatched detached task {task_name}")
    print(f"[full_flow] input:  {args.url}")
    print(f"[full_flow] plan:   keep {args.tracks} of {args.gen_tracks or args.tracks + 2} "
          f"generated  |  Vol {args.volume}  |  privacy {args.privacy}"
          + ("  |  upload OFF" if args.no_upload else ""))
    if params["restore_models"]:
        print(f"[full_flow] {', '.join(params['restore_models'])} will unload shortly "
              "(restored when the flow finishes)")
    if not args.no_upload and not TOKEN_FILE.exists():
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

        # Free the GPU BEFORE any generation: unload whatever LM model(s) were resident at
        # dispatch -- typically the local Claude Code model (~15.9 GB), a *different* identifier
        # than QWOPUS, so the downstream unload_model(QWOPUS) calls would never evict it and the
        # very first GPU stage (remix/ACE) would OOM/thrash. Each later stage loads+unloads its
        # own model and runs sequentially, so this one up-front unmount is enough; restore_models
        # in the finally remounts them when the flow ends (same contract as gen_image.py).
        if restore:
            emit(f"=== freeing GPU: unloading {', '.join(restore)} ===")
            for m in restore:
                unload_model(m)

        try:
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
    params = {"url": args.url, "tracks": args.tracks, "gen_tracks": args.gen_tracks,
              "volume": args.volume, "privacy": args.privacy, "no_upload": args.no_upload,
              "reuse_report": args.reuse_report, "cover_strength": args.cover_strength,
              "out_dir": str((SESSIONS / ts).resolve()), "task_name": None,
              "log": str(LOG_DIR / f"FullFlow_fg_{ts}.log"), "restore_models": loaded_models()}
    params_path = LOG_DIR / f"FullFlow_fg_{ts}.json"
    params_path.write_text(json.dumps(params), encoding="utf-8")
    print(f"[full_flow] foreground run; log + console -> {params['log']}")
    work(str(params_path))


def main() -> None:
    ap = argparse.ArgumentParser(description="Run the whole channel pipeline from one input song.")
    ap.add_argument("--url", help="YouTube/yt-dlp URL of the input song (inspiration source)")
    ap.add_argument("--tracks", type=int, default=2, help="tracks to KEEP in the volume (default 2)")
    ap.add_argument("--gen-tracks", type=int, default=None, dest="gen_tracks",
                    help="how many to generate before keeping the best --tracks (default: tracks+2)")
    ap.add_argument("--volume", type=int, default=0, help="volume number for title/cover (default 0)")
    ap.add_argument("--privacy", choices=["private", "unlisted", "public"], default="private")
    ap.add_argument("--no-upload", action="store_true", help="stop after metadata; don't upload")
    ap.add_argument("--foreground", action="store_true",
                    help="run synchronously in this process with live logging (no Task Scheduler)")
    ap.add_argument("--reuse-report", default=None,
                    help="skip generation; use an existing remix report (.md/.json path) -- debug/resume")
    ap.add_argument("--cover-strength", type=float, default=None, dest="cover_strength",
                    help="pass source audio to ACE as cover reference with this strength (0–1); "
                         "default None = pure text2music inspiration mode")
    ap.add_argument("--params-file", help="internal: invoked by the scheduled task")
    args = ap.parse_args()

    if args.params_file:
        work(args.params_file)
        return
    if not args.url and not args.reuse_report:
        sys.exit("--url is required (or --reuse-report to skip generation)")
    if args.foreground:
        run_foreground(args)
    else:
        dispatch(args)


if __name__ == "__main__":
    main()
