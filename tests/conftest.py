"""Shared pytest fixtures for the music-channel test suite.

Adds src/ to sys.path so `from music_channel import ...` works without installing
the package, and provides a temp genre directory pre-populated with minimal YAML
fixtures so profile tests are isolated from the real config/genres files.
"""
import sys
from pathlib import Path

import pytest
import yaml

# Make `music_channel` importable without an editable install.
SRC = Path(__file__).resolve().parents[1] / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))


# ---------------------------------------------------------------------------
# Minimal genre YAML fixtures used by profile tests
# ---------------------------------------------------------------------------

BASE_GENRE = {
    "name": "test_base",
    "display_name": "Test Base",
    "music_prompt": "a chill test beat",
    "bpm_range": [100, 120],
    "key_pool": ["in C major", "in A minor"],
    "lead_pool": ["piano", "guitar"],
    "bass_pool": ["deep sub bass", "punchy mid-bass"],
    "mood_pool": ["calm", "energetic"],
    "effects_pool": ["reverb swells", "tape stop"],
    "prompt_variations": ["with lush pads", "with crisp hi-hats", "with a catchy hook"],
    "length_range_sec": [120, 180],
    "vocal_length_range_sec": [90, 120],
    "moods": ["Chill", "Atmospheric"],
    "themes": ["Night Drive", "City Lights"],
    "hashtags": ["testgenre", "chillbeats"],
    "title_template": "{{ mood }} Test Mix | Vol {{ volume }}",
    "vocal": {"voice": "warm female vocal", "language": "en"},
    "lora": {"path": "D:/lora/test/final", "scale": 0.35},
}

FORK_GENRE = {
    "name": "test_fork",
    "base": "test_base",
    "prompt_add": "with extra sparkle",
    "vocal": {"voice": "breathy tenor", "keyscale": "F minor", "instrumental": True},
}

VOCAL_FORK = {
    "name": "test_vocal",
    "base": "test_base",
    # Single-prompt wiring: the vocal character lives in the prompt (not a code-appended
    # voice), so put it in prompt_add for the build_caption vocal test.
    "prompt_add": "with a soaring soprano vocal up front",
    "vocal": {"voice": "soaring soprano", "keyscale": "", "instrumental": False},
}

# Legacy wiring: profiles that still set `ace_style` (forks / non-liquid genres) get the
# short display_name + ace_style caption, with the voice appended in code.
LEGACY_GENRE = {
    "name": "test_legacy",
    "display_name": "Test Legacy",
    "music_prompt": "a legacy beat",
    "ace_style": "soulful and atmospheric",
    "bpm_range": [100, 120],
    "vocal": {"voice": "warm alto", "language": "en", "instrumental": False},
}

SIMPLE_GENRE = {
    "name": "test_simple",
    "music_prompt": "simple genre no extras",
}


@pytest.fixture()
def genre_dir(tmp_path, monkeypatch):
    """Temp directory with minimal genre YAMLs; patches profiles.GENRE_DIR."""
    for cfg in [BASE_GENRE, FORK_GENRE, VOCAL_FORK, LEGACY_GENRE, SIMPLE_GENRE]:
        (tmp_path / f"{cfg['name']}.yaml").write_text(
            yaml.dump(cfg), encoding="utf-8"
        )

    import music_channel.profiles as profiles
    monkeypatch.setattr(profiles, "GENRE_DIR", tmp_path)
    monkeypatch.setattr(profiles, "BAKED_DIR", tmp_path / "baked")
    (tmp_path / "baked").mkdir()
    return tmp_path


@pytest.fixture()
def baked_dir(genre_dir):
    """Adds a baked profile YAML inside genre_dir/baked/ and returns its path."""
    baked = {
        "name": "baked_test",
        "display_name": "Baked Test",
        "music_prompt": "baked genre prompt",
    }
    p = genre_dir / "baked" / "baked_test.yaml"
    p.write_text(yaml.dump(baked), encoding="utf-8")
    return genre_dir / "baked"
