"""Engine: ACE-Step 1.5 — full songs with real SUNG vocals (local, GPU).

Runs under `D:\\ai-music\\.venv-ace15`. Uses the pure-PyTorch LM backend
(`backend="pt"`) so no vllm/nano-vllm is needed on Windows — that is why vocals
are possible here at all: nano-vllm has no Windows build, which once looked like a
hard blocker. `pt` needs no vllm/triton/flash-attn, and torchcodec is optional too
(the pipeline tries soundfile first, so its Windows load failure doesn't matter).
Not a slow fallback: benchmarked 2026-06-17 on the RTX 4080 SUPER (16 GB),
`acestep-v15-turbo` DiT + `acestep-5Hz-lm-1.7B` LM with `offload_to_cpu=True`
render a 90 s vocal track in ~34 s after load. Weights auto-download on first run
into ACE_ROOT's `checkpoints/` (~9.4 GB) — budget the disk, it is not a hang. The same
`config/genres/*.yaml` profiles that drive SA3 drive this engine: the caption is
the profile prompt + a sung-vocal descriptor (`profiles.build_caption`), and
vocal lyrics are supplied by the driving agent (Claude Code) via `--lyrics-file`
(instrumental runs need none). No local LLM is involved. Those files may carry the
`=== TITLES === / === LYRICS ===` contract (`parse_lyrics_text`), which is how the
agent's track-name candidates reach `name_tracks.py` (via a `.lyrictitle` sidecar).

Usage (one or more profiles in a single process = models load once):
  D:/ai-music/.venv-ace15/Scripts/python.exe src/music_channel/ace15.py \
      liquid_dnb [more_profiles...] [--seed N] [--out-dir output/<session>]
Prints `Wrote <path>` per track (the same output contract every engine script follows).

Input-based remix (audio-to-audio): pass `--cover <src.wav>` to run ACE's `cover`
task instead of text2music — it VAE-encodes the source as structural context and
re-denoises it toward the caption (override the profile caption with `--caption`,
the DnB "destination"). `--cover-noise` is the destructiveness knob (0 = diverge
hard from the source, 1 = stay faithful). Driven by src/music_channel/remix.py.
"""
import argparse
import os
import random
import sys
from pathlib import Path

# ponytail: Windows console defaults to cp1252 → emoji in log lines (✅ etc.) crash on print.
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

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
from music_channel.profiles import (
    ace_bpm_for,
    ace_keyscale_for,
    ace_voice_for,
    build_caption,
    duration_for,
    instrumental_structure,
    is_instrumental,
    load_genre,
    lora_for,
    pick_ace_style,
    pick_bpm,
    vocal_keyscale,
)

# Turbo is the PROVEN-WORKING render (~34s/track, comprehensible music). Switching to 2B SFT
# (50 steps + CFG) made the output "incomprehensible as music" — so we stay on turbo and instead
# address the "too high / autotuned" complaint via the pinned keyscale + warm-low voice
# (which don't change the render method). See docs/ENGINE_NOTES.md for the saga.
DIT_CONFIG = "acestep-v15-xl-turbo"   # 4B XL turbo — same 8-step/no-CFG render, higher quality;
                                       # fits 16 GB per the repo's own tier6a calibration (offload
                                       # VAE/text-encoder, DiT stays on GPU). 2B turbo is the fallback.
LM_MODEL = "acestep-5Hz-lm-1.7B"      # text/lyric-aware 5Hz LM
STEPS = 8                             # turbo distillation sweet-spot (user 2026-07-01) — the model
                                       # is distilled FOR 8 steps; extra passes just add cost, not
                                       # quality. ODE solver accepts 1–20 (no hard clamp) but 8 is
                                       # the intended turbo render. Override with --steps if needed.
GUIDANCE = 7.0                        # DiT CFG is turbo-IGNORED (inference.py docstring: "Only
                                       # support for non-turbo model") so this is a no-op on turbo;
                                       # set to the UI default 7.0 anyway (user 2026-07-01).
# The EFFECTIVE CFG on turbo is the 5Hz LM's OWN CFG (lm_cfg_scale): it runs whenever thinking=True
# and steers the LM's planning via lm_negative_prompt (the DiT's guidance_scale never fires on turbo).
# So "use cfg=3 + negative on turbo" (user 2026-06-26) = raise THIS from its 2.0 default to 3.0.
LM_CFG_SCALE = 3.0                     # 5Hz-LM CFG; stronger negative-prompt steering than default 2.0
# Timestep-shift factor. ACE's docs/en/INFERENCE.md (param table + Example 4 "Using Shift
# Parameter (Turbo Model)") recommend shift=3.0 for the distilled turbo: it redistributes the
# denoise budget so high-frequency detail resolves cleaner (the harsh/piercing upper-mid+high
# "sweep" we otherwise have to repair in mastering is a generation artifact, not a missing EQ —
# this addresses it at the source).
SHIFT = 3.0
# LM temperature for text2music — lower = more faithful caption execution (tighter genre
# consistency), higher = more natural/varied LM planning. 0.85 is the model/UI default; we dropped to
# 0.1-with-LoRA, which made the LM stiff. Unified to 0.4 (user 2026-07-01) — a middle ground that
# keeps genre fidelity without collapsing musicality. A profile's own `lm_temperature` or
# --lm-temperature still overrides (precedence in main()).
LM_TEMPERATURE_DEFAULT = 0.4
LM_TEMPERATURE = LM_TEMPERATURE_DEFAULT   # live value generate_one reads; main() may override per profile/CLI
# PMI "Global Quality Score" pass threshold (--score-min). Default 0.4 across all profiles/genres
# (user 2026-07-01) — best-of-N-until-pass per song slot. --score-min 0 keeps every take (logs the
# score, rejects nothing); pass a higher value to be stricter. See pmi_score.py.
DEFAULT_SCORE_MIN = 0.4
SCORE_MIN = DEFAULT_SCORE_MIN
# CoT caption rewrite. ACE's GenerationParams defaults `use_cot_caption=True`, which makes the 5Hz
# LM PARAPHRASE/expand our caption (Chain-of-Thought) before the DiT ever sees it — UNLESS all four
# metas (bpm+keyscale+timesig+duration) are pinned, and we deliberately leave KEY free, so the bypass
# never fired and the rewrite was silently active on every render. Our captions are the dense,
# A/B-tuned, LoRA-matched kind the DiT should get VERBATIM; the ACE tutorial's own rule is "want
# control? write more details" + "with thinking mode the LM has weaker caption generalization than
# DiT". So we feed the caption RAW (False). `thinking` + `use_cot_metas` stay ON — we still want the
# LM to plan audio codes and infer a coherent FREE key. `--cot-caption` re-enables the rewrite for
# experiments. (Verified in installed inference.py:805 + llm_inference.py:1249/1393.)
USE_COT_CAPTION = False
# Song length. Default ON: sample within the profile's length_range_sec [min,max] per call, so every
# track lands inside a set min/max (predictable lengths for multi-track playlist videos). Varies per
# call (rng) → seedless-safe. Profiles with no length_range_sec fall back to -1.0 = MODEL-INFERRED
# (the documented turbo quality default — LM picks a coherent length, no 16-bar snap). `--no-bound-length`
# forces model-inferred everywhere.
BOUND_LENGTH = True

# The non-distilled XL BASE model (CFG + ~64 steps) is a SEPARATE premium render path —
# `src/music_channel/ace15_base.py`, not a flag here. It needs its own recipe (use_adg,
# cfg_interval, guidance, shift) and must NOT load the turbo-trained liquid_dnb LoRA (that
# combination renders NOISE). Keeping ace15.py turbo-only avoids that footgun.

# The trained liquid-DnB style LoRA is the CHANNEL DEFAULT now (user, 2026-06-19): scale 0.35
# was chosen as the sweet spot after a 0.30-0.40 sweep. Loaded automatically by every ace15
# run (the orchestrator shells out without flags, so it picks these up); pass --no-lora to
# disable or --lora/--lora-scale to override. If the adapter dir is absent we warn + skip.
DEFAULT_LORA = r"D:\ai-music\lora\liquid_dnb\final"
DEFAULT_LORA_SCALE = 1.0     # fallback when a profile sets no `lora.scale`; profiles override (user 2026-07-01)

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
        use_flash_attention=True,   # flash_attn IS installed + 4080S is Ada (8.9 ≥ 8.0) → FlashAttn-2
                                    # engages; ACE auto-falls back to SDPA if unavailable (user 2026-06-26)
        quantization=None,          # 16-bit (bf16) — NO int8/fp8. The handler only quantizes when
                                    # explicitly asked; the GUI's auto-int8 default lives in
                                    # acestep_v15_pipeline.py, NOT here (so we were already bf16). Pinned
                                    # explicit per user 2026-06-26 ("we need 16 by default").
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


def parse_lyrics_files(spec: str) -> list[str]:
    """Split a --lyrics-files spec (comma-separated paths) into an ordered, de-blanked list.
    One path per track; order is preserved (track i sings file i)."""
    return [f.strip() for f in spec.split(",") if f.strip()]


TITLES_MARK = "=== TITLES ==="
# "=== LONG ===" is the legacy alias kept from the old dual LONG/SHORT arc contract.
LYRICS_MARKS = ("=== LYRICS ===", "=== LONG ===")


def parse_lyrics_text(text: str):
    """Parse the agent's lyric-file output contract (`docs/lyrics/GUIDELINE_PROMPT.md`).

        === TITLES ===
        <one title candidate per line, best first>
        === LYRICS ===
        <the lyrics>

    Returns `{"lyrics": ..., "titles": [...]}` when the TITLES block is present (the shape
    `generate_one` already reads for the `.lyrictitle` sidecar → `name_tracks`), else a plain
    string. A file with NO markers is returned unchanged — that is still a valid lyrics file.
    Marker lines are never part of the returned lyrics, so they can't get sung. Marker match is
    case-insensitive — a miscased marker (e.g. "=== titles ===") must still be recognized as a
    marker rather than silently sung as a lyric line."""
    lines = text.splitlines()
    ti = next((i for i, ln in enumerate(lines) if ln.strip().upper() == TITLES_MARK), None)
    li = next((i for i, ln in enumerate(lines) if ln.strip().upper() in LYRICS_MARKS), None)
    if ti is None and li is None:
        return text                                   # plain lyrics file — unchanged behaviour
    if li is None or (ti is not None and li < ti):
        # Half a contract: we can't tell titles from lyrics, and guessing would either sing the
        # marker block or silently drop the song's words. Fail loudly instead.
        raise SystemExit(f"lyrics file has '{TITLES_MARK}' but no following "
                         f"'{LYRICS_MARKS[0]}' — fix the file or drop the markers")
    body = "\n".join(lines[li + 1:]).strip("\n")
    if ti is None:
        return body                                   # lyrics marker only, no titles
    return {"lyrics": body,
            "titles": [ln.strip() for ln in lines[ti + 1:li] if ln.strip()]}


def load_lyrics_file(path: str):
    """Read one agent-written lyrics file through the TITLES/LYRICS contract."""
    return parse_lyrics_text(Path(path).read_text(encoding="utf-8"))


def for_profile(genre: dict, lyrics):
    """Instrumental profiles must NOT sing the agent's words: `instrumental=` alone does not stop
    ACE singing non-empty lyrics, so a mixed run needs the token swapped in here (user 2026-06-28).
    Drops any title candidates with them — an instrumental gets a vibe+seed name."""
    return lyrics if not is_instrumental(genre) else "[Instrumental]"


def write_lyrics(genres: dict, seeds: dict, count: int = 1,
                 force_instrumental: bool = False) -> dict:
    """Return `count` lyric sets per profile — NO local LLM.

    The channel writes vocal lyrics with the driving agent (Claude Code) and feeds them
    in via `--lyrics-file`; this is the fallback for a run launched WITHOUT that flag.
    Per profile:
      - instrumental / `force_instrumental` → the ACE `[Instrumental]` token
      - a profile carrying fixed `vocal.lyrics` → those lyrics
      - a vocal profile with nothing supplied → FALLBACK_LYRICS (+ a warning to pass
        `--lyrics-file` with agent-written lyrics for real, per-song vocals)
    Returns `{profile: [entry, ...]}` (length `count`) so a `--count N` run stays N tracks.
    `seeds` is unused (kept for the call signature ace15_base shares).
    """
    out = {}
    for name, g in genres.items():
        if force_instrumental or is_instrumental(g):
            out[name] = ["[Instrumental]"] * count
            continue
        fixed = (g.get("vocal") or {}).get("lyrics")
        if fixed:
            out[name] = [fixed] * count
            continue
        print(f"[lyrics] {name}: no --lyrics-file supplied — using fallback lyrics; pass "
              f"--lyrics-file with agent-written lyrics for real per-song vocals", flush=True)
        out[name] = [FALLBACK_LYRICS] * count
    return out


def _dcw_kwargs(thinking: bool) -> dict:
    """DCW (Differential Correction in Wavelet domain) — ACE's training-free, per-frequency-band
    sampler correction (docs/en/DCW.md), on by default and wired into xl_turbo. It corrects the
    SNR-t drift that hurts high-frequency reconstruction — exactly the band where ACE/turbo
    harshness lives — so tuning its high-band strength is a source-side cleanliness lever.

    Per the doc the optimum depends on LLM Think state: Think mode wants MORE high-band correction
    (scaler 0.02 / high 0.06); non-Think the reverse (0.05 / 0.02). Our text2music path runs
    thinking=True, the cover path thinking=False — so we key the values off `thinking` rather than
    inheriting the single (non-Think) installed default for both."""
    # dcw_wavelet="haar" is ACE's own default AND the only natively-fast basis (non-Haar falls
    # back to the slower PyTorch path — service_generate_execute.py); pin it explicitly.
    if thinking:
        return dict(dcw_enabled=True, dcw_mode="double", dcw_wavelet="haar",
                    dcw_scaler=0.02, dcw_high_scaler=0.06)
    return dict(dcw_enabled=True, dcw_mode="double", dcw_wavelet="haar",
                dcw_scaler=0.05, dcw_high_scaler=0.02)


def _select_lyrics(lyrics) -> str:
    """write_lyrics returns a {"lyrics": ...} dict — pull the lyrics out. A plain string
    (instrumental token, fixed `vocal.lyrics`, or --lyrics-file) passes through."""
    if isinstance(lyrics, dict):
        return lyrics.get("lyrics") or FALLBACK_LYRICS
    return lyrics


def generate_one(dit, llm, genre: dict, lyrics, out_dir: Path, seed: int | None = None, *,
                 caption_override: str | None = None, cover: str | None = None,
                 cover_noise: float = 0.2, cover_strength: float = 0.7,
                 force_instrumental: bool = False) -> Path:
    from acestep.inference import GenerationConfig, GenerationParams, generate_music

    # `seed` drives OUR picks only (caption/bpm/key/flavour rng) + logging — seed=None => fresh
    # per take, --seed N => reproducible picks for A/B. The DIFFUSION seed is left to ACE: we pass
    # seed=-1 + use_random_seed=True (the ACE UI default) so ACE draws its own noise seed every
    # render. Our seed never touches the audio (GenerationConfig.use_random_seed ignores params.seed).
    if seed is None:
        seed = random.randint(0, 2**31 - 1)
    rng = random.Random(seed)
    inst = force_instrumental or is_instrumental(genre)
    # Lyrics-derived title candidates (vocal tracks only) — capture now, before `lyrics` is
    # reassigned to the chosen arc string below, and persist next to the wav for name_tracks.
    title_cands = lyrics.get("titles") if isinstance(lyrics, dict) else None
    # Pick the ACE flavour ONCE so its key can be paired to it (festive keys with the festive
    # flavour, etc. — see profiles.pick_ace_style / ace_keyscale_for). (None, None) on the
    # single-prompt path or a genre without ace_style_pool → key falls back to vocal_keyscale.
    flavour_idx, flavour = pick_ace_style(genre, rng)
    flavour_voice = ace_voice_for(genre, flavour_idx, rng)   # singer paired to the flavour
    # A remix supplies its own DnB target caption; otherwise build it from the profile.
    caption = caption_override or build_caption(genre, rng, style_override=flavour,
                                                voice_override=flavour_voice)
    bpm = ace_bpm_for(genre, flavour_idx, rng) or pick_bpm(genre, rng)   # BPM paired to the flavour
    lang = "" if inst else (genre.get("vocal") or {}).get("language", "en")
    # CFG is now LIVE on turbo (GUIDANCE>1, user 2026-06-26), so feed the genre's REAL
    # negative_prompt — it steers the render away from the listed defects. Falls back to ACE's
    # sentinel when a profile sets none.
    neg_prompt = genre.get("negative_prompt") or "NO USER INPUT"

    if cover:
        # Input-based (audio-to-audio) remix. ACE's `cover` task VAE-encodes the
        # source as audio context and re-denoises it toward `caption`; the LM is
        # skipped (caption/lyrics come straight from params) and DURATION IS LOCKED
        # to the source (trimmed upstream). Key is left to the source (keyscale="").
        # cover_noise_strength: 0 = diverge hard from the source (most destructive),
        # 1 = stay faithful.
        # Cover duration is locked to the (full-length) source. Cover is usually instrumental
        # anyway, so the lyrics rarely matter here.
        lyrics = _select_lyrics(lyrics)
        meta = {"seed": seed, "caption": caption, "bpm": bpm, "keyscale": "",
                "duration": "source", "structure": lyrics, "task": "cover",
                "cover_noise": cover_noise, "cover_strength": cover_strength,
                "steps": STEPS, "guidance": GUIDANCE, "shift": SHIFT}
        print(f"[ace15][seed {seed}] COVER noise={cover_noise} strength={cover_strength}"
              f"{' [instrumental]' if inst else ''} :: {caption}")
        params = GenerationParams(
            task_type="cover", thinking=False,
            caption=caption, lyrics=lyrics, instrumental=inst,
            src_audio=str(cover), audio_cover_strength=cover_strength,
            cover_noise_strength=cover_noise,
            bpm=bpm, keyscale="", timesignature="4",
            vocal_language=lang, lm_negative_prompt=neg_prompt,
            inference_steps=STEPS, guidance_scale=GUIDANCE, shift=SHIFT, seed=-1,  # ACE self-seeds (UI default)
            infer_method="ode",
            enable_normalization=False,   # raw level — only mastering alters volume
            **_dcw_kwargs(thinking=False),
        )
    else:
        lyrics = _select_lyrics(lyrics)
        # Key PAIRED to the flavour picked above (ace_keyscale_pools[flavour_idx]); falls back to
        # the pinned/pool key when the flavour has no paired pool.
        keyscale = ace_keyscale_for(genre, flavour_idx, rng) or vocal_keyscale(genre, rng)
        # No structure pool: instrumental takes render the bare "[Instrumental]" token and ACE
        # self-arranges. Duration — instrumental = random leaning long; vocal = counted from the
        # agent's lyrics. --no-bound-length forces -1.0 (model-inferred). See profiles.duration_for.
        dur = duration_for(genre, lyrics, inst, rng) if BOUND_LENGTH else -1.0
        # Instrumental takes: if the genre carries a `structure:` block, replace the bare
        # "[Instrumental]" token with a length-scaled section skeleton (bars derived from dur+bpm).
        # No-op (bare token) without the block or with unknown length. See profiles.instrumental_structure.
        if inst:
            lyrics = instrumental_structure(genre, dur, bpm, rng)
        meta = {"seed": seed, "caption": caption, "bpm": bpm, "keyscale": keyscale,
                "duration": ("auto" if dur < 0 else f"{dur:.0f}s ({dur/60:.1f}min)"),
                "structure": lyrics, "task": "text2music", "instrumental": inst,
                "lm_temperature": LM_TEMPERATURE, "lm_cfg_scale": LM_CFG_SCALE,
                "steps": STEPS, "guidance": GUIDANCE, "shift": SHIFT}
        print(f"[ace15][seed {seed}] dur={'auto' if dur < 0 else f'{dur:.0f}s'} {bpm}bpm {keyscale}"
              f"{' [instrumental]' if inst else ''} :: {caption}")
        params = GenerationParams(
            task_type="text2music", thinking=True,
            caption=caption, lyrics=lyrics, instrumental=inst,
            bpm=bpm, keyscale=keyscale, timesignature="4",
            vocal_language=lang, duration=dur,
            lm_negative_prompt=neg_prompt, lm_cfg_scale=LM_CFG_SCALE,   # the EFFECTIVE turbo CFG
            inference_steps=STEPS, guidance_scale=GUIDANCE, shift=SHIFT, seed=-1,  # ACE self-seeds (UI default)
            infer_method="ode", lm_temperature=LM_TEMPERATURE,
            use_cot_caption=USE_COT_CAPTION,   # False = DiT gets our caption verbatim (see note above)
            enable_normalization=False,   # raw level: ACE's default -1 dBFS peak-normalize is OFF;
                                          # ALL volume/loudness comes from the mastering stage only
            **_dcw_kwargs(thinking=True),
        )
    # use_random_seed=True (the ACE UI default) => ACE draws its own DiT noise seed every render,
    # ignoring params.seed. Explicit here so the seed semantics are obvious on this path.
    config = GenerationConfig(batch_size=1, audio_format="flac", use_random_seed=True)  # FLAC = lossless + lighter/faster than WAV
    result = generate_music(dit, llm, params=params, config=config, save_dir=str(out_dir))
    if not result.success:
        raise RuntimeError(f"generate failed: {result.status_message}")

    src = Path(result.audios[0]["path"])            # ACE writes a uuid filename
    dst = out_dir / f"{genre['name']}_{seed}.flac"  # rename to our convention
    src.replace(dst)
    # Drop the lyric-title candidates beside the track (keyed by the same profile_seed stem) so
    # name_tracks names this track after its own words. Consumed + deleted there.
    if title_cands:
        dst.with_suffix(".lyrictitle").write_text("\n".join(title_cands), encoding="utf-8")
    # ACE-native PMI "Global Quality Score" gate (only when --score-min is set). Instrument-aware:
    # score_take drops lyrics+language for an instrumental. Scorer failure must NOT kill a run —
    # fall back to score=None (unscored → the caller keeps the take). See pmi_score.py.
    score = None
    cond = {}
    if SCORE_MIN is not None:
        try:
            from music_channel.pmi_score import score_take
            # audio_codes live in audios[i]["params"] (the audio dict is {path,tensor,key,
            # sample_rate,params}), NOT at top level; lm_metadata is in extra_outputs.
            a0 = result.audios[0]
            audio_codes = (a0.get("params") or {}).get("audio_codes", "")
            score, cond = score_take(llm, audio_codes, caption, lyrics,
                                     (result.extra_outputs or {}).get("lm_metadata"),
                                     instrumental=inst)
            print(f"[ace15][seed {seed}] score={score:.4f} min={SCORE_MIN} "
                  f"{'PASS' if score >= SCORE_MIN else ('UNSCORED' if score < 0 else 'FAIL')} :: {cond}",
                  flush=True)
        except Exception as e:
            import traceback
            print(f"[ace15][seed {seed}] score failed (keeping take): {e!r}", flush=True)
            traceback.print_exc()
            score = None
    return dst, score, cond, meta


def main() -> None:
    global STEPS, SHIFT, USE_COT_CAPTION, LM_TEMPERATURE, LM_CFG_SCALE, BOUND_LENGTH, SCORE_MIN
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
    ap.add_argument("--steps", type=int, default=None,
                    help="DiT inference steps. Default 20 (turbo documented max; distilled for 8 "
                         "but extra passes add refinement). Use --steps 8 to revert to distillation "
                         "sweet-spot. For the CFG base path use ace15_base.py instead.")
    ap.add_argument("--shift", type=float, default=None,
                    help="Timestep-shift factor (ACE INFERENCE.md). Default 3.0 — the documented "
                         "turbo recommendation (cleaner highs).")
    ap.add_argument("--cot-caption", action="store_true",
                    help="re-enable the 5Hz LM's CoT caption rewrite (default OFF: the DiT receives "
                         "our tuned caption verbatim). For A/B experiments only.")
    ap.add_argument("--lyrics-file", default=None,
                    help="agent-written lyrics file used for ALL profiles. For A/B tests that must "
                         "hold lyrics constant while varying another knob. May carry the "
                         "'=== TITLES === / === LYRICS ===' contract (see parse_lyrics_text) — the "
                         "titles become the track's name candidates; a bare lyrics file also works.")
    ap.add_argument("--lyrics-files", default=None,
                    help="comma-separated list of lyrics files, ONE PER TRACK — renders all of them "
                         "in a single invocation so the model loads ONCE (no per-track remount). "
                         "Sets count = number of files; track i sings file i. The agent-driven "
                         "multi-song vocal path (vs per-song processes that reload every time). "
                         "Each file may carry its own '=== TITLES ===' block (see --lyrics-file).")
    ap.add_argument("--lm-temperature", type=float, default=None,
                    help="Override the 5Hz LM temperature (default: 0.4, or the profile's own). "
                         "Lower = tighter caption execution; higher = more variation.")
    ap.add_argument("--lm-cfg", type=float, default=None,
                    help="Override LM_CFG_SCALE (5Hz-LM CFG, default 3.0). Higher = stronger "
                         "negative-prompt steering.")
    ap.add_argument("--bound-length", action=argparse.BooleanOptionalAction, default=True,
                    help="Bound song length to the profile's length_range_sec [min,max] (sampled "
                         "per track). ON by default; --no-bound-length forces model-inferred length. "
                         "Profiles without length_range_sec fall back to model-inferred either way.")
    ap.add_argument("--count", type=int, default=1,
                    help="Number of tracks per profile, generated one at a time in-process (models "
                         "load once, no remount). Each track is a fully independent song — its OWN "
                         "caption/bpm/key/length AND its OWN fresh lyrics (avoid-list threaded so no "
                         "two share a hook). --count N == N seedless runs. With --seed: seed, seed+1, "
                         "…. Default: 1.")
    ap.add_argument("--score-min", type=float, default=DEFAULT_SCORE_MIN,
                    help="Reject+DELETE takes below this ACE-native PMI 'Global Quality Score' (0-1) and "
                         "REGENERATE that song slot until one passes (UNBOUNDED by default — runs forever; "
                         "cap with --max-attempts). Only a pass survives on disk; every attempt's score is "
                         "recorded in score_sheets.txt. Instrument-aware: instrumentals are graded on "
                         f"caption+metadata only (lyrics+language dropped). Default {DEFAULT_SCORE_MIN} "
                         "across all profiles/genres; --score-min 0 keeps every take (log-only, no "
                         "rejection). See pmi_score.py.")
    ap.add_argument("--max-attempts", type=int, default=None,
                    help="Optional cap on renders per song slot. Default: none — re-roll until a pass "
                         "(forever). When set and the cap is hit with no pass, the best-scoring take is "
                         "kept (not deleted) so the slot isn't left empty.")
    args = ap.parse_args()

    STEPS = args.steps if args.steps is not None else 8
    SHIFT = args.shift if args.shift is not None else 3.0   # documented turbo recommendation
    USE_COT_CAPTION = args.cot_caption                      # default False — feed caption raw to DiT
    BOUND_LENGTH = args.bound_length                        # sample length within length_range_sec
    SCORE_MIN = args.score_min                               # None = gate off; float = best-of-N per slot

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
    # Default LM temperature is 0.4 (unified). A profile may set its OWN `lm_temperature` (e.g.
    # vaporwave 0.2 — a touch more LM freedom to fight sameness on an instrumental genre).
    # Precedence: --lm-temperature > profile > LM_TEMPERATURE_DEFAULT.
    prof_lm_temp = genres[args.profiles[0]].get("lm_temperature")
    LM_TEMPERATURE = (args.lm_temperature if args.lm_temperature is not None
                      else prof_lm_temp if prof_lm_temp is not None
                      else LM_TEMPERATURE_DEFAULT)
    # A profile may also set its own `lm_cfg_scale` (the EFFECTIVE turbo CFG — see LM_CFG_SCALE).
    # Precedence: --lm-cfg > profile > module default.
    prof_lm_cfg = genres[args.profiles[0]].get("lm_cfg_scale")
    LM_CFG_SCALE = (args.lm_cfg if args.lm_cfg is not None
                    else prof_lm_cfg if prof_lm_cfg is not None
                    else LM_CFG_SCALE)
    if args.lyrics_files and args.lyrics_file:
        raise SystemExit("pass --lyrics-files OR --lyrics-file, not both")
    # is_instrumental honours ALLOW_VOCALS, so on a non-vocal take every profile correctly gets
    # the "[Instrumental]" token instead of the lyrics (see for_profile).
    if args.lyrics_files:
        # ONE FILE PER TRACK, single invocation → model loads once (no per-track remount). This is
        # the multi-song vocal path: track i sings file i; count is derived from the file list.
        files = parse_lyrics_files(args.lyrics_files)
        if not files:
            raise SystemExit("--lyrics-files was empty")
        args.count = len(files)
        contents = [load_lyrics_file(f) for f in files]
        lyrics = {p: [for_profile(genres[p], c) for c in contents] for p in args.profiles}
    elif args.lyrics_file:
        # Same fixed lyrics across the whole count (A/B: hold lyrics constant, vary another knob).
        fixed = load_lyrics_file(args.lyrics_file)
        lyrics = {p: ([for_profile(genres[p], fixed)] * args.count) for p in args.profiles}
    else:
        lyrics = write_lyrics(genres, seeds, args.count, force_instrumental=args.instrumental)  # LLM loaded then unloaded
    # Invariant: one lyric set per track (a --count N run is N independent songs).
    assert all(len(v) == args.count for v in lyrics.values()), "lyrics must be count-length per profile"
    dit, llm = init_models(lora_path=lora_path, lora_scale=lora_scale)  # then ACE models load
    # Models load ONCE; the loop stays in-process (no unmount/remount between tracks). Each track
    # calls generate_one separately so it samples its OWN caption/bpm/key/length (anti-sameness) —
    # no shared-style batching. Seedless by default (seed=None → random per track); an explicit
    # --seed makes a reproducible seed, seed+1, … sequence for A/B.
    def _gen(p, i, seed):
        return generate_one(dit, llm, genres[p], lyrics[p][i], out_dir, seed,
                            caption_override=args.caption, cover=args.cover,
                            cover_noise=args.cover_noise, cover_strength=args.cover_strength,
                            force_instrumental=args.instrumental)

    def _discard(path):
        # Housekeeping: drop a rejected take and its lyric-title sidecar.
        path.unlink(missing_ok=True)
        path.with_suffix(".lyrictitle").unlink(missing_ok=True)

    # One score sheet per run — EVERY kept song's PMI sheet, PASSES first then FAILS/UNSCORED, so a
    # run where nothing clears the gate still records the scores. Rewritten after each song (ordered)
    # so a partial run keeps what it produced.
    sheet_path = out_dir / "score_sheets.txt"
    sheet_path.unlink(missing_ok=True)
    sheets = []   # (passed: bool, text)

    def _record_sheet(label, track, score, attempt, cond, meta):
        meta = meta or {}
        lines = [
            "=" * 72,
            f"{track.name}    [{label}]",
            f"  global score : {score:.4f}   (gate min {SCORE_MIN:.2f}, attempt {attempt})",
            "-" * 72,
            "  SETTINGS",
            f"    seed        : {meta.get('seed', '?')}",
            f"    bpm         : {meta.get('bpm', '?')}",
            f"    keyscale    : {meta.get('keyscale', '?') or '(none)'}",
            f"    duration    : {meta.get('duration', '?')}",
            f"    lm_temp     : {meta.get('lm_temperature', '-')}",
            f"    lm_cfg      : {meta.get('lm_cfg_scale', '-')}",
            f"    steps/shift : {meta.get('steps', '-')} / {meta.get('shift', '-')}",
            f"    guidance    : {meta.get('guidance', '-')}",
            "  CAPTION",
            f"    {meta.get('caption', '?')}",
            "  STRUCTURE",
        ]
        struct = str(meta.get("structure", "")).strip()
        lines += [f"    {ln}" for ln in struct.splitlines()] or ["    (bare [Instrumental])"]
        lines += ["-" * 72, "  PMI CONDITION SCORES"]
        conds = [f"    {k:<16}{v:.4f}" for k, v in sorted(cond.items(), key=lambda kv: -kv[1])]
        lines += conds or ["    (unscored — no LM codes to grade against)"]
        sheets.append((label == "PASS", "\n".join(lines)))
        ordered = [t for p, t in sheets if p] + [t for p, t in sheets if not p]
        sheet_path.write_text("\n".join(ordered) + "\n", encoding="utf-8")

    for p in args.profiles:
        for i in range(args.count):
            seed = None if args.seed is None else args.seed + i
            try:
                if SCORE_MIN is None:
                    out, _, _, _ = _gen(p, i, seed)
                    print(f"Wrote {out}")
                    continue
                # Re-roll this slot until a render clears the gate; DELETE every failing take — only a
                # PASS survives on disk (a fail survives only when an optional --max-attempts cap is hit
                # with no pass). Unbounded by default (runs forever until a pass). EVERY attempt's score
                # is recorded in the sheet BEFORE a fail is discarded, so the run's scores are never lost.
                # Retries reuse the slot's lyrics (rejecting bad RENDERS, not words) → no LLM reload.
                best = None   # (score, path, cond) — the current survivor
                attempt = 0
                while True:
                    aseed = None if args.seed is None else args.seed + i * 100000 + attempt
                    out, score, cond, meta = _gen(p, i, aseed)
                    s = -1.0 if score is None else score
                    label = "PASS" if s >= SCORE_MIN else ("UNSCORED" if s < 0 else "FAIL")
                    _record_sheet(label, out, s, attempt + 1, cond, meta)   # record EVERY attempt, then maybe discard
                    attempt += 1
                    if best is None or s > best[0]:
                        if best is not None:
                            _discard(best[1])
                        best = (s, out, cond)
                    else:
                        _discard(out)
                    if s >= SCORE_MIN or s < 0:   # pass, or unscorable (can't gate → keep, don't re-roll)
                        break
                    if args.max_attempts and attempt >= args.max_attempts:   # optional cap, no pass
                        break
                passed = best[0] >= SCORE_MIN
                print(f"{'Wrote' if passed else 'KEPT BEST (no pass — cap hit)'} {best[1]} "
                      f"score={best[0]:.4f} min={SCORE_MIN} attempts={attempt}")
            except Exception as e:
                print(f"FAILED {p} track {i}: {e}")


if __name__ == "__main__":
    main()
