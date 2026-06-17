"""The engine boundary — the ONLY model-specific knowledge in the baker.

The core pipeline (download/segment/analyze -> refs/analysis.json) is model-agnostic:
it fingerprints the source once. Everything downstream is per-engine, driven by this
table. Each spec says how to invoke the engine (venv python, script, seed flag) and —
crucially — which profile fields that engine actually CONSUMES, so synthesis and the
bake-loop tweaks target the right knobs:

- SA3 (`build_prompt`) reads the rich `music_prompt` + all the `*_pool`s + variations.
- ACE 1.5 (`build_caption`) IGNORES `music_prompt`; it keys off `display_name` (the
  style string, lower-cased), `bpm_range`, the `vocal:` block, and `effects_pool`.

So we bake a SEPARATE profile per engine from the same analysis: baked_<name>_<engine>.
"""

PY_SA3 = r"D:\ai-music\.venv\Scripts\python.exe"
PY_ACE = r"D:\ai-music\.venv-ace15\Scripts\python.exe"

SPECS = {
    "sa3": {
        "py": PY_SA3,
        "script": "src/music_channel/music.py",
        "seed_flag": None,            # SA3 takes the seed positionally
        # fields SA3 generates from (synth fills these; tweak revises music_prompt)
        "consumes": ["music_prompt", "negative_prompt", "key_pool", "lead_pool",
                     "mood_pool", "prompt_variations", "effects_pool", "bpm_range"],
        "tweak_field": "music_prompt",
    },
    "ace15": {
        "py": PY_ACE,
        "script": "src/music_channel/ace15.py",
        "seed_flag": "--seed",
        # ACE's caption is built from these; music_prompt/pools are irrelevant to it
        "consumes": ["display_name", "bpm_range", "vocal", "effects_pool"],
        "tweak_field": "display_name",
    },
}


def profile_name(base: str, engine: str) -> str:
    return f"baked_{base}_{engine}"
