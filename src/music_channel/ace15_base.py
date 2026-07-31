"""Engine: ACE-Step 1.5 XL **BASE** — premium / final-version render path (local, GPU).

Separate from `ace15.py` (the 8-step turbo default) on purpose. This drives the
non-distilled XL 4B base DiT (`acestep-v15-xl-base`) with CFG. The SAFE recipe is
EMPIRICAL, not the doc's "best quality" one:

    inference_steps=32, guidance_scale=7.0, use_adg=False, cfg_interval 0.0-1.0,
    shift=3.0, infer_method="ode", DCW OFF, thinking OFF, audio_format="flac", NO LoRA.
    (This mirrors ACE's OWN native base defaults — get_ui_control_config in the UI.)

Why not the doc recipe: the non-distilled base/sft CFG path is FRAGILE and warps to
"alien noise" under aggressive guidance/correction — a known upstream issue
(ace-step/ACE-Step-1.5 #1220, Comfy-Org/ComfyUI #12322). A bisect (2026-06-25) found
DCW, ADG, and cfg>=8 each alien the output, and thinking=True / cfg>=8 also wreck the
DnB tempo. The --adg/--dcw/--think/higher-guidance flags are opt-in experiment ONLY.
CAVEAT: even tuned, LoRA-free base lacks the DnB *character* (sub-bass + breakbeat) the
liquid_dnb LoRA gives turbo — the real fix for on-brand base is a base-targeted LoRA.

Why a standalone script: base is a different render contract from turbo (CFG on,
slow many-step) and must NOT load the turbo-trained liquid_dnb LoRA (its adapter
targets `acestep-v15-xl-turbo`; riding it on base also renders noise). Base is a
premium A/B path — far slower than turbo's ~34 s/track, so it is NOT a batch-28
prepare engine. Text2music only; audio-to-audio/remix stays on turbo `ace15.py`.

Runs under `D:\\ai-music\\.venv-ace15` (same env as ace15.py):
  D:/ai-music/.venv-ace15/Scripts/python.exe src/music_channel/ace15_base.py \
      liquid_dnb [more_profiles...] [--seed N] [--out-dir output/<session>]
Prints `Wrote <path>` per track (same contract as ace15.py / music.py).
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

from music_channel import (
    cache_env,  # noqa: F401  pins HF/torch/acestep caches to NVMe (import before model libs)
    session,
)

# Reuse the turbo engine's lyric pre-compute + helpers verbatim (no turbo-global coupling).
from music_channel.ace15 import (
    _dcw_kwargs,
    _select_lyrics,
    for_profile,
    load_lyrics_file,
    write_lyrics,
)
from music_channel.profiles import (
    ace_bpm_for,
    ace_keyscale_for,
    ace_voice_for,
    build_caption,
    is_instrumental,
    load_genre,
    pick_ace_style,
    pick_bpm,
    pick_duration,
    vocal_keyscale,
)

LM_MODEL = "acestep-5Hz-lm-1.7B"      # text/lyric-aware 5Hz LM (same as turbo)
DIT_CONFIG = "acestep-v15-xl-base"    # non-distilled XL 4B base DiT (CFG path)

# SAFE base recipe — empirically tuned (2026-06-25), matches ACE's OWN native base defaults
# (get_ui_control_config in the Gradio UI: pure-base steps=32, shift=3.0, DCW off, LM/thinking off,
# guidance shown ~7). NOT the doc's "best quality" recipe: the non-distilled base/sft CFG path is
# FRAGILE (known upstream issue — ace-step/ACE-Step-1.5 #1220, Comfy-Org/ComfyUI #12322). A bisect
# here found the failure modes: DCW, ADG, and cfg>=8 each ALIEN the output, while thinking=True and
# cfg>=8 also WRECK the DnB tempo (LM plans ~117 BPM instead of the 87/174 half-time feel). The
# knobs below default to this safe set; --adg/--dcw/--think/higher --guidance are opt-in (expect
# noise / wrong tempo). NOTE: even tuned perfectly, LoRA-free base lacks the DnB *character* (heavy
# sub-bass + rolling breakbeat) the liquid_dnb LoRA gives turbo — no param reproduces it; the real
# fix is a base-targeted LoRA.
STEPS = 32        # ACE's own pure-base UI default (SFT models use 50)
GUIDANCE = 7.0    # moderate CFG; 8+ breaks tempo, thins sub-bass, edges to alien on base
ADG = False       # Adaptive Dual Guidance — ON renders alien on base (--adg to experiment)
SHIFT = 3.0       # ACE's own base default (shift_value=3.0); shift 1.0 sounded worse by ear
DCW_ON = False    # NO DCW on base (a turbo clean-highs lever; it aliens base) (--dcw to experiment)


def init_models_base(lora_path: str | None = None, lora_scale: float = 1.0):
    """Init the XL base DiT (CFG path) + the 5Hz LM. No LoRA by default — the channel's
    liquid_dnb LoRA targets the TURBO DiT and must not ride the base weights (noise risk)."""
    from acestep.handler import AceStepHandler
    from acestep.llm_inference import LLMHandler

    dit = AceStepHandler()
    msg, ok = dit.initialize_service(
        project_root=ACE_ROOT, config_path=DIT_CONFIG,
        device="auto", offload_to_cpu=True,   # ~18.8 GB bf16 only fits 16 GB with offload
    )
    if not ok:
        raise RuntimeError(f"DiT init failed: {msg}")

    # Opt-in only. Default path is LoRA-free base; a base-TARGETED adapter could go here later.
    if lora_path and not Path(lora_path).exists():
        print(f"[ace15_base] LoRA path {lora_path} not found — skipping LoRA (base DiT only)")
    elif lora_path:
        m = dit.load_lora(lora_path)
        print(f"[ace15_base] load_lora (scale {lora_scale}): {m}")
        if not m.startswith("❌"):
            print(f"[ace15_base] set_lora_scale: {dit.set_lora_scale(lora_scale)}")
            print(f"[ace15_base] set_use_lora: {dit.set_use_lora(True)}")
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


def generate_one_base(dit, llm, genre: dict, lyrics, out_dir: Path, seed: int, *,
                      caption_override: str | None = None, force_instrumental: bool = False,
                      thinking: bool = True) -> Path:
    """Render ONE text2music track on the base DiT. Mirrors ace15.generate_one's text2music
    branch + output contract, but with the base CFG recipe (guidance/ADG/cfg_interval)."""
    from acestep.inference import GenerationConfig, GenerationParams, generate_music

    rng = random.Random(seed)
    inst = force_instrumental or is_instrumental(genre)
    # Lyrics-derived title candidates (vocal tracks only) — capture before `lyrics` is reassigned.
    title_cands = lyrics.get("titles") if isinstance(lyrics, dict) else None
    flavour_idx, flavour = pick_ace_style(genre, rng)   # pair the flavour + its key + voice (profiles)
    flavour_voice = ace_voice_for(genre, flavour_idx, rng)
    caption = caption_override or build_caption(genre, rng, style_override=flavour,
                                                voice_override=flavour_voice)
    bpm = ace_bpm_for(genre, flavour_idx, rng) or pick_bpm(genre, rng)   # BPM paired to the flavour
    lang = "" if inst else (genre.get("vocal") or {}).get("language", "en")
    # CFG is LIVE on the base model, so the genre's real negative_prompt does something here
    # (unlike turbo, which ignores it). Falls back to ACE's sentinel.
    neg_prompt = genre.get("negative_prompt") or "NO USER INPUT"

    duration = pick_duration(genre, rng, instrumental=inst)
    lyrics = _select_lyrics(lyrics)
    # Key PAIRED to the flavour (ace_keyscale_pools[flavour_idx]); else pinned (not "") so vocals
    # don't drift high/atonal.
    keyscale = ace_keyscale_for(genre, flavour_idx, rng) or vocal_keyscale(genre)
    print(f"[ace15_base][seed {seed}] {duration}s {bpm}bpm {keyscale} steps={STEPS} cfg={GUIDANCE} "
          f"adg={ADG} shift={SHIFT}{' [instrumental]' if inst else ''} :: {caption}")
    params = GenerationParams(
        task_type="text2music", thinking=thinking,
        caption=caption, lyrics=lyrics, instrumental=inst,
        bpm=bpm, keyscale=keyscale, timesignature="4/4",
        vocal_language=lang, duration=duration, lm_negative_prompt=neg_prompt,
        inference_steps=STEPS, guidance_scale=GUIDANCE, use_adg=ADG,
        cfg_interval_start=0.0, cfg_interval_end=1.0, shift=SHIFT, infer_method="ode",
        seed=-1, enable_normalization=False,   # ACE self-seeds (UI default); raw level — only mastering alters volume
        **(_dcw_kwargs(thinking=thinking) if DCW_ON else dict(dcw_enabled=False)),
    )
    # use_random_seed=True (ACE UI default) => ACE draws its own DiT noise seed each render, ignoring
    # params.seed. The `seed` arg above only drives our picks rng + the output filename.
    config = GenerationConfig(batch_size=1, audio_format="flac", use_random_seed=True)  # FLAC = lossless + lighter than WAV
    result = generate_music(dit, llm, params=params, config=config, save_dir=str(out_dir))
    if not result.success:
        raise RuntimeError(f"generate failed: {result.status_message}")

    src = Path(result.audios[0]["path"])            # ACE writes a uuid filename
    dst = out_dir / f"{genre['name']}_{seed}.flac"  # rename to our convention
    src.replace(dst)
    # Drop the lyric-title candidates beside the track so name_tracks can name it after its words.
    if title_cands:
        dst.with_suffix(".lyrictitle").write_text("\n".join(title_cands), encoding="utf-8")
    return dst


def main() -> None:
    global STEPS, GUIDANCE, SHIFT, ADG, DCW_ON
    ap = argparse.ArgumentParser(description="ACE-Step 1.5 XL base (premium CFG render).")
    ap.add_argument("profiles", nargs="+")
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--out-dir", default=None)
    ap.add_argument("--steps", type=int, default=None, help="DiT inference steps (default 50).")
    ap.add_argument("--guidance", type=float, default=None,
                    help="CFG scale (default 7; base warps to noise at 8+).")
    # The flags below are EXPERIMENTAL — each empirically renders 'alien noise' on the fragile base
    # CFG path (turbo-only levers / known upstream issue). Default OFF; opt-in only for A/B.
    ap.add_argument("--shift", type=float, default=None,
                    help="Timestep shift (default 3.0 = ACE's base default; lower sounded worse).")
    ap.add_argument("--adg", action="store_true",
                    help="EXPERIMENTAL Adaptive Dual Guidance (base-only) — renders alien on base.")
    ap.add_argument("--dcw", action="store_true",
                    help="EXPERIMENTAL DCW wavelet latent correction — a turbo lever; aliens base.")
    ap.add_argument("--think", action="store_true",
                    help="EXPERIMENTAL songwriter LM blueprint (thinking=True); default off for base.")
    ap.add_argument("--instrumental", action="store_true",
                    help="force instrumental (no sung vocals).")
    ap.add_argument("--lyrics-file", default=None,
                    help="agent-written lyrics file, used for ALL profiles — for A/B. May carry "
                         "the '=== TITLES === / === LYRICS ===' contract (ace15.parse_lyrics_text).")
    ap.add_argument("--lora", default=None,
                    help="OPT-IN base-targeted LoRA adapter dir. Default: none (LoRA-free base). "
                         "Do NOT pass the turbo liquid_dnb LoRA here — it targets the turbo DiT.")
    ap.add_argument("--lora-scale", type=float, default=1.0)
    args = ap.parse_args()

    STEPS = args.steps if args.steps is not None else STEPS
    GUIDANCE = args.guidance if args.guidance is not None else GUIDANCE
    SHIFT = args.shift if args.shift is not None else SHIFT
    ADG = args.adg or ADG
    DCW_ON = args.dcw or DCW_ON
    thinking = args.think

    out_dir = Path(args.out_dir) if args.out_dir else session.new_session_dir()
    out_dir.mkdir(parents=True, exist_ok=True)

    genres = {p: load_genre(p) for p in args.profiles}
    seeds = {p: (args.seed if args.seed is not None else random.randint(0, 2**31 - 1))
             for p in args.profiles}

    if args.lyrics_file:
        # Same TITLES/LYRICS contract as ace15.py: titles (when present) ride along as name
        # candidates; an instrumental profile still gets the token, never the agent's words.
        fixed = load_lyrics_file(args.lyrics_file)
        lyrics = {p: for_profile(genres[p], fixed) for p in args.profiles}
    else:
        lyrics = write_lyrics(genres, seeds, force_instrumental=args.instrumental)  # LLM loaded then unloaded
    dit, llm = init_models_base(lora_path=args.lora, lora_scale=args.lora_scale)
    print(f"[ace15_base] {DIT_CONFIG} | steps={STEPS} cfg={GUIDANCE} adg={ADG} shift={SHIFT} "
          f"think={thinking} lora={args.lora or 'none'}")
    for p in args.profiles:
        try:
            out = generate_one_base(dit, llm, genres[p], lyrics[p], out_dir, seeds[p],
                                    force_instrumental=args.instrumental, thinking=thinking)
            print(f"Wrote {out}")
        except Exception as e:
            print(f"FAILED {p}: {e}")


if __name__ == "__main__":
    main()
