"""Synthesize per-engine candidate profiles from refs/analysis.json.

The analysis is model-agnostic (one fingerprint of the source). Synthesis branches
per engine (see engine_specs.py): each engine gets its OWN baked_<name>_<engine>.yaml
shaped for the fields it actually consumes, all derived from the same analysis.

- SA3   -> rich `music_prompt` + key/lead/mood pools + variations (build_prompt).
- ACE15 -> a descriptive `display_name` STYLE string (what build_caption keys on),
           the `vocal:` block (from the dominant vocal tag), `effects_pool`, bpm.

    PY=D:/ai-music/.venv-baker/Scripts/python.exe
    $PY profile_baker/profile_synth.py --name liquid_baked --engine sa3,ace15 [--llm gemma]
"""
import argparse
import json
import re
from pathlib import Path

import yaml

import llm
from engine_specs import SPECS, profile_name

HERE = Path(__file__).resolve().parent
REFS = HERE / "refs"
BAKED_DIR = HERE / "baked_profiles"

NEGATIVE = ("harsh, distorted, muddy, off-beat, noisy, clipping, thin weak bass, quiet, "
            "shrill piercing high vocals, falsetto, off-key vocals, harsh sibilance")
EFFECTY = {"reverse reverb swells", "chopped vocal samples", "vinyl crackle and warmth"}

PROMPT_SYSTEM = (
    "You write concise prompts for an instrumental music generator (Stable Audio). "
    "Output ONE single line: a comma-separated prompt describing the genre, "
    "instrumentation, harmony, groove and atmosphere. No lyrics, no track title, no "
    "commentary, no markdown, no quotes. Keep it vivid but under 60 words."
)
STYLE_SYSTEM = (
    "You write a short STYLE tag for a song generator (ACE-Step). Output ONE single "
    "line, comma-separated, under 14 words. It MUST begin with 'drum and bass' and "
    "name the rolling breakbeat groove; then add the key sonic/mood descriptors. No "
    "instrumentation lists, no commentary, no quotes, no markdown."
)

# DnB is a fixed-tempo genre: hard-lock the range so half-time detection or a loose
# reference percentile can't drift profiles out of the 170-175 BPM pocket.
DNB_BPM_RANGE = [170, 175]


def _key_phrase(key: str) -> str:
    note, _, mode = key.partition(" ")
    return f"in {note} minor, deep and emotive" if mode == "minor" else f"in {note} major with bright lifts"


def _voice_for(vocals: list) -> dict:
    """Pick a TUNED sung-voice block. We don't auto-force instrumental from a
    'no vocals' CLAP tag — ACE should still sing if the profile wants it; set
    `vocal.instrumental: true` by hand for a truly instrumental profile. All voices
    are warm + lower-register to avoid the shrill/high vocals we got before."""
    top = vocals[0][0] if vocals else ""
    if "male" in top:
        return {"voice": "warm soulful male vocals, deep low-mid register, mellow and emotive",
                "language": "en"}
    if "female" in top:
        return {"voice": "warm soulful female vocals, deep low alto register, mellow and emotive, "
                         "no high notes or falsetto", "language": "en"}
    # 'instrumental with no vocals' lands here too: a sparse, wordless-leaning warm
    # voice that sits low and fits an instrumental-led track (e.g. Kairos). Kept
    # deliberately low/dark — earlier 'airy' phrasing pushed ACE into a shrill,
    # too-high intro.
    return {"voice": "soft warm female vocals in a deep low alto register, sparse wordless ooh "
                     "textures, mellow and dark, sitting low in the mix, no high notes",
            "language": "en"}


def _llm_line(system: str, user: str, model: str | None, fallback: str) -> str:
    if model:
        out = llm.chat(system, user, model=model, temperature=0.7, max_tokens=180)
        if out:
            return re.sub(r"\s+", " ", out.splitlines()[0]).strip().strip('"')
    return fallback


def _sa3_profile(name: str, agg: dict, model: str | None) -> dict:
    leads = ", ".join(agg["lead_tags"][:3])
    moods = ", ".join(agg["mood_tags"][:3])
    tex = ", ".join(agg["texture_tags"][:4])
    user = (f"Genre: liquid/melodic drum and bass derived from a reference mix. "
            f"~{agg['bpm_range'][0]}-{agg['bpm_range'][1]} BPM. Dominant leads: {leads}. "
            f"Moods: {moods}. Textures: {tex}. Keys often {', '.join(agg['dominant_keys'][:3])}. "
            f"Write the prompt.")
    fallback = (f"melodic liquid drum and bass, {moods}, {tex}, {leads}, warm rounded sub bass, "
                f"crisp rolling breakbeats, lush jazzy chords, spacious reverb, organic and musical")
    music_prompt = _llm_line(PROMPT_SYSTEM, user, model, fallback)
    return {
        "name": profile_name(name, "sa3"),
        "display_name": f"Baked {name.replace('_', ' ').title()} (SA3)",
        "_baked_from": "profile_baker reference analysis (refs/analysis.json), engine=sa3",
        "music_prompt": music_prompt,
        "negative_prompt": NEGATIVE,
        "bpm_range": DNB_BPM_RANGE,
        "key_pool": [_key_phrase(k) for k in agg["dominant_keys"]],
        "lead_pool": [f"led by {t}" for t in agg["lead_tags"]],
        "effects_pool": [t for t in agg["texture_tags"] if t in EFFECTY] or
                        ["reverse reverb swells", "chopped vocal samples"],
        "mood_pool": list(agg["mood_tags"]),
        "prompt_variations": [t for t in agg["texture_tags"] if t not in EFFECTY][:6] +
                             ["a key change that lifts the final section",
                              "stripped-back atmospheric breakdown then the beat rolls back in"],
        "length_range_sec": [120, 210],
        "moods": ["Soulful", "Dreamy", "Uplifting", "Late Night", "Emotional"],
        "themes": ["Rainy City", "Midnight Drive", "Ocean Sunrise", "Neon Reflections"],
    }


def _ace15_profile(name: str, agg: dict, model: str | None) -> dict:
    moods = ", ".join(agg["mood_tags"][:3])
    user = (f"Genre: melodic/liquid drum and bass from a reference mix, ~172 BPM. "
            f"Moods: {moods}. Write the style tag.")
    fallback = "drum and bass, rolling liquid breakbeats, melodic, soulful, atmospheric"
    style = _llm_line(STYLE_SYSTEM, user, model, fallback)
    return {
        "name": profile_name(name, "ace15"),
        # display_name IS the style string ACE keys on (build_caption lower-cases it)
        "display_name": style,
        "_baked_from": "profile_baker reference analysis (refs/analysis.json), engine=ace15",
        # ACE uses build_caption (ignores music_prompt), but keep a valid music_prompt so
        # build_prompt never KeyErrors if this profile is ever loaded by an SA3 path.
        "music_prompt": f"{style}, warm rounded sub bass, lush jazzy chords, spacious reverb",
        "negative_prompt": NEGATIVE,
        "bpm_range": DNB_BPM_RANGE,
        "vocal": _voice_for(agg.get("vocals", [])),
        "effects_pool": [t for t in agg["texture_tags"] if t in EFFECTY] or
                        ["reverse reverb swells", "chopped vocal samples"],
        "length_range_sec": [120, 210],
        "moods": ["Soulful", "Dreamy", "Uplifting", "Late Night", "Emotional"],
        "themes": ["Rainy City", "Midnight Drive", "Ocean Sunrise", "Neon Reflections"],
    }


_BUILDERS = {"sa3": _sa3_profile, "ace15": _ace15_profile}


def synth(name: str, engines: list[str], llm_choice: str = "qwopus",
          analysis: Path | None = None) -> list[Path]:
    agg = json.loads((analysis or REFS / "analysis.json").read_text(encoding="utf-8"))["aggregate"]
    model = None if llm_choice == "none" else {
        "gptoss": llm.GPT_OSS, "qwopus": llm.QWOPUS,
        "qwopus_fallback": llm.QWOPUS_FALLBACK, "gemma": llm.GEMMA,
    }[llm_choice]
    if model:
        llm.load(model)
    try:
        profiles = {e: _BUILDERS[e](name, agg, model) for e in engines}
    finally:
        if model:
            llm.unload(model)

    BAKED_DIR.mkdir(parents=True, exist_ok=True)
    written = []
    for engine, profile in profiles.items():
        out = BAKED_DIR / f"{profile['name']}.yaml"
        with open(out, "w", encoding="utf-8") as f:
            yaml.safe_dump(profile, f, sort_keys=False, allow_unicode=True, width=100)
        written.append(out)
        key = "music_prompt" if engine == "sa3" else "display_name"
        print(f"[synth] {engine}: wrote {out.name}")
        print(f"         {key}: {profile[key]}")
    return written


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", default="liquid_baked", help="base name (-> baked_<name>_<engine>.yaml)")
    ap.add_argument("--engine", default="sa3,ace15")
    ap.add_argument("--llm", choices=["gptoss", "qwopus", "qwopus_fallback", "gemma", "none"], default="gptoss")
    ap.add_argument("--analysis", default=None, help="analysis json (default refs/analysis.json)")
    args = ap.parse_args()
    engs = [e.strip() for e in args.engine.split(",") if e.strip() in SPECS]
    if not engs:
        raise SystemExit(f"no valid engines in '{args.engine}' (choose from {list(SPECS)})")
    synth(args.name, engs, args.llm, Path(args.analysis) if args.analysis else None)
