"""Engine: ACE-Step 1.5 — full songs with real SUNG vocals (local, GPU).

Runs under `D:\\ai-music\\.venv-ace15`. Uses the pure-PyTorch LM backend
(`backend="pt"`) so no vllm/nano-vllm is needed on Windows. The same
`config/genres/*.yaml` profiles that drive SA3 drive this engine: the caption is
the profile prompt + a sung-vocal descriptor (`profiles.build_caption`), and
lyrics are written per run by the local LLM (`lyrics_llm`), themed from the
profile's moods/themes — unless the profile's `vocal.lyrics` is set.

To dodge VRAM contention on the 16 GB card, ALL lyrics are written first (LLM
loaded, then unloaded) before the ACE models load.

Usage (one or more profiles in a single process = models load once):
  D:/ai-music/.venv-ace15/Scripts/python.exe src/music_channel/ace15.py \
      liquid_dnb [more_profiles...] [--seed N] [--out-dir output/<session>]
Prints `Wrote <path>` per track (same contract as music.py).

Input-based remix (audio-to-audio): pass `--cover <src.wav>` to run ACE's `cover`
task instead of text2music — it VAE-encodes the source as structural context and
re-denoises it toward the caption (override the profile caption with `--caption`,
the DnB "destination"). `--cover-noise` is the destructiveness knob (0 = diverge
hard from the source, 1 = stay faithful). Driven by profile_baker/remix.py.
"""
import argparse
import os
import random
import sys
from pathlib import Path

# FFmpeg shared DLLs (defensive: only used if any torchaudio fallback fires).
_FF = r"D:\ai-music\ffmpeg-shared\ex71\ffmpeg-n7.1-latest-win64-gpl-shared-7.1\bin"
if os.path.isdir(_FF):
    os.add_dll_directory(_FF)
    os.environ["PATH"] = _FF + os.pathsep + os.environ.get("PATH", "")

ACE_ROOT = r"D:\ai-music\ACE-Step-1.5"
CHECKPOINT_DIR = os.path.join(ACE_ROOT, "checkpoints")
sys.path.insert(0, ACE_ROOT)
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from music_channel import cache_env  # noqa: F401  pins HF/torch/acestep caches to NVMe (import before model libs)
from music_channel import lyrics_llm, session
from music_channel.profiles import (
    build_caption, is_instrumental, load_genre, lora_for, pick_bpm, pick_duration,
    vocal_keyscale,
)

# Turbo is the PROVEN-WORKING render (~34s/track, comprehensible music). Switching to 2B SFT
# (50 steps + CFG) made the output "incomprehensible as music" — so we stay on turbo and instead
# address the "too high / autotuned" complaint via the pinned keyscale + warm-low voice
# (which don't change the render method). See ace-sft-vocal-settings memory for the saga.
DIT_CONFIG = "acestep-v15-xl-turbo"   # 4B XL turbo — same 8-step/no-CFG render, higher quality;
                                       # fits 16 GB per the repo's own tier6a calibration (offload
                                       # VAE/text-encoder, DiT stays on GPU). 2B turbo is the fallback.
LM_MODEL = "acestep-5Hz-lm-1.7B"      # text/lyric-aware 5Hz LM
STEPS = 8                             # turbo sweet spot (the original working value)
GUIDANCE = 1.0                        # turbo ignores CFG; kept explicit

# The trained liquid-DnB style LoRA is the CHANNEL DEFAULT now (user, 2026-06-19): scale 0.35
# was chosen as the sweet spot after a 0.30-0.40 sweep. Loaded automatically by every ace15
# run (the orchestrator shells out without flags, so it picks these up); pass --no-lora to
# disable or --lora/--lora-scale to override. If the adapter dir is absent we warn + skip.
DEFAULT_LORA = r"D:\ai-music\lora\liquid_dnb\final"
DEFAULT_LORA_SCALE = 0.403   # unified vocals+instrumentals default (user 2026-06-21)

FALLBACK_LYRICS = (
    "[Intro]\n[Verse]\nLate night city glow\nWhispers come and go\n\n"
    "[Chorus]\nHold on, don't let go\nFloating on the radio\n\n[Instrumental]\n[Verse]\n"
    "Drifting soft and slow\n[Outro]\n"
)


def init_models(lora_path: str | None = None, lora_scale: float = 1.0):
    from acestep.handler import AceStepHandler
    from acestep.llm_inference import LLMHandler

    dit = AceStepHandler()
    msg, ok = dit.initialize_service(
        project_root=ACE_ROOT, config_path=DIT_CONFIG,
        device="auto", offload_to_cpu=True,
    )
    if not ok:
        raise RuntimeError(f"DiT init failed: {msg}")

    # Optional style LoRA (e.g. the liquid-DnB tuner adapter). Path is a PEFT
    # adapter dir (adapter_config.json + adapter_model.safetensors) or LoKr file.
    if lora_path and not Path(lora_path).exists():
        print(f"[ace15] LoRA path {lora_path} not found — skipping LoRA (base DiT only)")
    elif lora_path:
        m = dit.load_lora(lora_path)
        print(f"[ace15] load_lora (scale {lora_scale}): {m}")
        if not m.startswith("❌"):
            print(f"[ace15] set_lora_scale: {dit.set_lora_scale(lora_scale)}")
            print(f"[ace15] set_use_lora: {dit.set_use_lora(True)}")
        else:
            raise RuntimeError(f"LoRA load failed: {m}")

    llm = LLMHandler()
    msg, ok = llm.initialize(
        checkpoint_dir=CHECKPOINT_DIR, lm_model_path=LM_MODEL,
        backend="pt", device="auto", offload_to_cpu=True, dtype=None,
    )
    if not ok:
        raise RuntimeError(f"LLM init failed: {msg}")
    return dit, llm


def write_lyrics(genres: dict, seeds: dict, force_instrumental: bool = False) -> dict:
    """Pre-compute lyrics for every profile while the lyric LLM is loaded.

    Instrumental profiles need no sung lyrics (just the ACE [Instrumental] token),
    so they skip the LLM entirely — and if EVERY profile is instrumental we never
    load the lyric model at all. `force_instrumental` (the remix default) makes
    every profile instrumental, so the LLM is never loaded.
    """
    if force_instrumental:
        return {name: "[Instrumental]" for name in genres}
    out = {name: "[Instrumental]" for name, g in genres.items() if is_instrumental(g)}
    vocal_genres = {name: g for name, g in genres.items() if not is_instrumental(g)}
    if not vocal_genres:
        return out
    lyrics_llm.load_model()
    try:
        vocal_names = list(vocal_genres)
        for i, (name, genre) in enumerate(vocal_genres.items(), 1):
            fixed = (genre.get("vocal") or {}).get("lyrics")
            if fixed:
                out[name] = fixed
                print(f"[lyrics {i}/{len(vocal_names)}] {name}: fixed (profile lyrics)", flush=True)
                continue
            rng = random.Random(seeds[name])
            vocal = genre.get("vocal") or {}
            print(f"[lyrics {i}/{len(vocal_names)}] {name}: writing both arcs...", flush=True)
            # Generate both arcs (long ≥2:34, short otherwise) in ONE call; generate_one picks by
            # the track's chosen length. Fall back per-variant so a single failed arc can't blank.
            # Craft + genre world come from the system prompt; brief = target tempo + arc (the old
            # random mood/theme driver is gone — see lyrics/ + TRACK_TO_BRIEF.md).
            variants = lyrics_llm.generate_lyrics_variants(
                bpm=pick_bpm(genre, rng), seed=seeds[name],
                style=genre.get("display_name", genre.get("name")),
                lyric_style=vocal.get("lyric_style"), voice=vocal.get("voice"),
            )
            lg = "ok" if variants.get("long") else "FALLBACK"
            sh = "ok" if variants.get("short") else "FALLBACK"
            titles = variants.get("titles") or []
            print(f"[lyrics {i}/{len(vocal_names)}] {name}: long={lg} short={sh} "
                  f"titles={titles or 'none'}", flush=True)
            # Keep the arcs (falling back per-arc) and carry the lyrics-derived title candidates
            # alongside so name_tracks can name the track after what it actually sings.
            entry = {k: (variants.get(k) or FALLBACK_LYRICS) for k in ("long", "short")}
            if titles:
                entry["titles"] = titles
            out[name] = entry
    finally:
        lyrics_llm.unload_model()
    return out


def _select_lyrics(lyrics, duration_sec: int) -> str:
    """Resolve a lyrics entry for a track of `duration_sec`. write_lyrics returns a
    {"long","short"} variant dict for generated vocals — pick the long arc only for 2:40+
    tracks, else the short arc (falling back across variants if one is missing). A plain
    string (instrumental token, fixed `vocal.lyrics`, or --lyrics-file) passes through."""
    if isinstance(lyrics, dict):
        key = "long" if duration_sec >= lyrics_llm.LONG_STRUCTURE_MIN_SEC else "short"
        return lyrics.get(key) or lyrics.get("long") or lyrics.get("short") or FALLBACK_LYRICS
    return lyrics


def generate_one(dit, llm, genre: dict, lyrics, out_dir: Path, seed: int, *,
                 caption_override: str | None = None, cover: str | None = None,
                 cover_noise: float = 0.2, cover_strength: float = 0.7,
                 force_instrumental: bool = False) -> Path:
    from acestep.inference import GenerationConfig, GenerationParams, generate_music

    rng = random.Random(seed)
    inst = force_instrumental or is_instrumental(genre)
    # Lyrics-derived title candidates (vocal tracks only) — capture now, before `lyrics` is
    # reassigned to the chosen arc string below, and persist next to the wav for name_tracks.
    title_cands = lyrics.get("titles") if isinstance(lyrics, dict) else None
    # A remix supplies its own DnB target caption; otherwise build it from the profile.
    caption = caption_override or build_caption(genre, rng)
    bpm = pick_bpm(genre, rng)
    lang = "" if inst else (genre.get("vocal") or {}).get("language", "en")

    if cover:
        # Input-based (audio-to-audio) remix. ACE's `cover` task VAE-encodes the
        # source as audio context and re-denoises it toward `caption`; the LM is
        # skipped (caption/lyrics come straight from params) and DURATION IS LOCKED
        # to the source (trimmed upstream). Key is left to the source (keyscale="").
        # cover_noise_strength: 0 = diverge hard from the source (most destructive),
        # 1 = stay faithful.
        # Cover duration is locked to the (full-length) source; pick the long arc. Cover is
        # usually instrumental anyway, so the variant choice rarely matters here.
        lyrics = _select_lyrics(lyrics, lyrics_llm.LONG_STRUCTURE_MIN_SEC)
        print(f"[ace15][seed {seed}] COVER noise={cover_noise} strength={cover_strength}"
              f"{' [instrumental]' if inst else ''} :: {caption}")
        params = GenerationParams(
            task_type="cover", thinking=False,
            caption=caption, lyrics=lyrics, instrumental=inst,
            src_audio=str(cover), audio_cover_strength=cover_strength,
            cover_noise_strength=cover_noise,
            bpm=bpm, keyscale="", timesignature="4/4",
            vocal_language=lang,
            inference_steps=STEPS, guidance_scale=GUIDANCE, seed=seed,
        )
    else:
        duration = pick_duration(genre, rng, instrumental=inst)
        lyrics = _select_lyrics(lyrics, duration)  # long arc for 2:40+, short otherwise
        keyscale = vocal_keyscale(genre)   # pinned (not "") so vocals stop drifting high/atonal
        print(f"[ace15][seed {seed}] {duration}s {bpm}bpm {keyscale}"
              f"{' [instrumental]' if inst else ''} :: {caption}")
        params = GenerationParams(
            task_type="text2music", thinking=True,
            caption=caption, lyrics=lyrics, instrumental=inst,
            bpm=bpm, keyscale=keyscale, timesignature="4/4",
            vocal_language=lang, duration=duration,
            inference_steps=STEPS, guidance_scale=GUIDANCE, seed=seed,
        )
    config = GenerationConfig(batch_size=1, audio_format="wav")
    result = generate_music(dit, llm, params=params, config=config, save_dir=str(out_dir))
    if not result.success:
        raise RuntimeError(f"generate failed: {result.status_message}")

    src = Path(result.audios[0]["path"])           # ACE writes a uuid filename
    dst = out_dir / f"{genre['name']}_{seed}.wav"  # rename to our convention
    src.replace(dst)
    # Drop the lyric-title candidates beside the track (keyed by the same profile_seed stem) so
    # name_tracks names this track after its own words. Consumed + deleted there.
    if title_cands:
        dst.with_suffix(".lyrictitle").write_text("\n".join(title_cands), encoding="utf-8")
    return dst


def main() -> None:
    global STEPS
    ap = argparse.ArgumentParser()
    ap.add_argument("profiles", nargs="+")
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--out-dir", default=None)
    ap.add_argument("--cover", default=None,
                    help="source audio to transform (runs ACE's cover/audio-to-audio task)")
    ap.add_argument("--cover-noise", type=float, default=0.2,
                    help="0=diverge hard from source (most destructive), 1=stay faithful")
    ap.add_argument("--cover-strength", type=float, default=0.7,
                    help="reference-audio influence (audio_cover_strength)")
    ap.add_argument("--caption", default=None,
                    help="override the profile caption (the DnB target for a remix)")
    ap.add_argument("--instrumental", action="store_true",
                    help="force instrumental (no sung vocals) — the remix default")
    ap.add_argument("--lora", default=None,
                    help="PEFT LoRA adapter dir to load onto the DiT. Default: resolve the FIRST "
                         f"profile's `lora.path` (see profiles.lora_for), else the channel default "
                         f"{DEFAULT_LORA}. Explicitly pass to override per-run.")
    ap.add_argument("--lora-scale", type=float, default=None,
                    help=f"LoRA influence 0-1. Default: the profile's `lora.scale`, else "
                         f"{DEFAULT_LORA_SCALE}. Lower = blend with base.")
    ap.add_argument("--no-lora", action="store_true", help="disable the default style LoRA (base DiT only)")
    ap.add_argument("--steps", type=int, default=STEPS,
                    help=f"DiT inference steps (default {STEPS}; turbo sweet spot. Try 12 for less "
                         f"robotic vocals — more denoising detail, ~50%% more render time)")
    ap.add_argument("--lyrics-file", default=None,
                    help="use these fixed lyrics for ALL profiles (skip the lyric LLM). For A/B "
                         "tests that must hold lyrics constant while varying another knob.")
    args = ap.parse_args()

    STEPS = args.steps   # override the turbo default (e.g. 12 for less-robotic vocals)

    out_dir = Path(args.out_dir) if args.out_dir else session.new_session_dir()
    out_dir.mkdir(parents=True, exist_ok=True)

    genres = {p: load_genre(p) for p in args.profiles}
    seeds = {p: (args.seed if args.seed is not None else random.randint(0, 2**31 - 1))
             for p in args.profiles}

    # Per-profile LoRA (genre-initiator): resolve the FIRST profile's `lora:` block,
    # falling back to the channel default. All profiles in one ACE call share ONE LoRA
    # (the DiT loads a single adapter), so don't mix genres in a single invocation.
    prof_lora_path, prof_lora_scale = lora_for(genres[args.profiles[0]])
    if args.no_lora:
        lora_path, lora_scale = None, 1.0
    else:
        lora_path = args.lora or prof_lora_path or DEFAULT_LORA
        lora_scale = (args.lora_scale if args.lora_scale is not None
                      else prof_lora_scale if prof_lora_scale is not None
                      else DEFAULT_LORA_SCALE)
    if args.lyrics_file:
        fixed = Path(args.lyrics_file).read_text(encoding="utf-8")
        lyrics = {p: fixed for p in args.profiles}   # fixed lyrics for all -> no lyric LLM
    else:
        lyrics = write_lyrics(genres, seeds, force_instrumental=args.instrumental)  # LLM loaded then unloaded
    dit, llm = init_models(lora_path=lora_path, lora_scale=lora_scale)  # then ACE models load
    for p in args.profiles:
        try:
            out = generate_one(dit, llm, genres[p], lyrics[p], out_dir, seeds[p],
                               caption_override=args.caption, cover=args.cover,
                               cover_noise=args.cover_noise, cover_strength=args.cover_strength,
                               force_instrumental=args.instrumental)
            print(f"Wrote {out}")
        except Exception as e:
            print(f"FAILED {p}: {e}")


if __name__ == "__main__":
    main()
