"""Tests for the autonomous mastering stack (src/music_channel/mastering/).

Deterministic and MODEL-FREE: synthetic signals exercise the pure DSP/logic so the suite stays
fast and GPU-free. The model-backed scorers (Audiobox/demucs) are validated by the build-time
smoke runs, not here; only their pure helpers are unit-tested (torch-guarded).

Run: D:/ai-music/.venv/Scripts/python.exe -m pytest tests/test_mastering.py
"""
import sys
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

# the mastering scripts aren't a package — add their dir to the path (conftest adds src/)
SCRIPTS = Path(__file__).resolve().parents[1] / "src" / "music_channel" / "mastering"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

SR = 48000


# ---------------------------------------------------------------------------
# demucs_tool — pure helper (torch-guarded so CI without torch skips cleanly)
# ---------------------------------------------------------------------------
class TestDemucsHelper:
    def test_rms_db_known_values(self):
        pytest.importorskip("torch")
        import demucs_tool
        assert abs(demucs_tool._rms_db(np.ones((1000, 2)))) < 1e-6        # full-scale -> 0 dB
        assert abs(demucs_tool._rms_db(np.full((1000, 2), 0.5)) + 6.02) < 0.1  # half -> ~-6 dB

    def test_voiced_frac_tone_vs_noise(self):
        """Voiced-fraction separates a vocal-like (harmonic) stem from instrumental noise/bleed."""
        pytest.importorskip("torch")
        import demucs_tool
        t = np.arange(int(3 * SR)) / SR
        harmonic = (0.5 * np.sin(2 * np.pi * 220 * t) + 0.3 * np.sin(2 * np.pi * 440 * t))
        noise = np.random.default_rng(0).standard_normal(int(3 * SR)) * 0.3
        assert demucs_tool._voiced_frac(harmonic.reshape(-1, 1), SR) > 0.5   # voiced
        assert demucs_tool._voiced_frac(noise.reshape(-1, 1), SR) < 0.3      # not voiced


# ---------------------------------------------------------------------------
# wiring — flags + agent exist (lock the contract the agent/engine depend on)
# ---------------------------------------------------------------------------
class TestWiring:
    def test_ozone_escalation_flags_present(self):
        src = (SCRIPTS / "ozone_tune.py").read_text(encoding="utf-8")
        for flag in ["--exciter", "--lowendfocus", "--deess-rx", "--declip", "--dereverb",
                     "--impact", "--denoise"]:
            assert flag in src, f"missing escalation flag {flag}"

    def test_agent_frontmatter(self):
        md = (Path(__file__).resolve().parents[1] / ".claude" / "agents" / "auto-master.md").read_text(encoding="utf-8")
        assert "name: auto-master" in md
        assert "tools: Bash, Read" in md
        assert "demucs" in md          # the buried-vocal tool must be documented

    def test_plugin_toolbox_doc_exists(self):
        doc = (Path(__file__).resolve().parents[1] / "docs" / "mastering" / "PLUGIN_TOOLBOX.md")
        assert doc.exists()
        assert "Master Rebalance" in doc.read_text(encoding="utf-8")  # documents why it's dropped


# ---------------------------------------------------------------------------
# stem_master — the STEM mastering path (wiring + the lossless-reassembly property)
# ---------------------------------------------------------------------------
class TestStemMaster:
    def test_ozone_stem_flags_present(self):
        src = (SCRIPTS / "ozone_tune.py").read_text(encoding="utf-8")
        assert "--stem" in src          # per-stem render: skip Maximizer/loudnorm
        assert "--mono-below" in src    # mono the sub at the source

    def test_extract_no_normalize_wired(self):
        src = (Path(__file__).resolve().parents[1] / "src" / "music_channel" / "ace15_extract.py").read_text(encoding="utf-8")
        assert "enable_normalization" in src   # stems at true level for reassembly
        assert "--normalize" in src            # opt back in for standalone auditioning

    def test_lossless_reassembly_and_drop(self, tmp_path):
        """residual + Σ g_i·stem ≡ source (the property the whole stem path relies on), and a
        silent stem is dropped. Pure DSP — imports stem_master lazily (skips if deps missing)."""
        sm = pytest.importorskip("stem_master")
        rng = np.random.default_rng(0); N = SR * 3
        s1 = (rng.standard_normal((N, 2)) * 0.1).astype(np.float32)
        s2 = (rng.standard_normal((N, 2)) * 0.1).astype(np.float32)
        src = (1.3 * s1 + 0.7 * s2 + rng.standard_normal((N, 2)).astype(np.float32) * 0.02)
        sil = (rng.standard_normal((N, 2)) * 1e-5).astype(np.float32)   # ~silent -> must drop
        for nm, arr in [("vocals", s1), ("bass", s2), ("brass", sil)]:
            sf.write(str(tmp_path / f"x__{nm}.wav"), arr, SR, subtype="PCM_24")
        sf.write(str(tmp_path / "x.wav"), src.astype(np.float32), SR, subtype="PCM_24")
        paths = {nm: str(tmp_path / f"x__{nm}.wav") for nm in ["vocals", "bass", "brass"]}
        kept, residual, sr, rep = sm.fit_stems(str(tmp_path / "x.wav"), paths)
        assert "brass" not in kept                  # silent stem dropped
        assert rep["null_db"] < -100                # exact reconstruction (float epsilon)
        assert abs(kept["vocals"][1] - 1.3) < 0.05 and abs(kept["bass"][1] - 0.7) < 0.05  # gains recovered
