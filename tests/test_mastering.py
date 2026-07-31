"""Tests for the autonomous auto-master stack (src/music_channel/mastering/).

Deterministic and MODEL-FREE: synthetic signals exercise the pure DSP/logic so the suite stays
fast and GPU-free. The model-backed scorers (Audiobox/CLAP/demucs/spectrogram) are validated by
the build-time smoke runs, not here; only their pure helpers are unit-tested (torch-guarded).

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

import auto_master  # noqa: E402  (imports master_score; no torch/pedalboard)
import master_score  # noqa: E402  (numpy/soundfile only)

SR = 48000


# ---------------------------------------------------------------------------
# synthetic-signal helpers
# ---------------------------------------------------------------------------
def _wav(tmp, name, y):
    p = tmp / name
    sf.write(str(p), y.astype(np.float32), SR)
    return str(p)


def _noise(dur=6.0, seed=0, amp=0.1):
    return np.random.default_rng(seed).standard_normal(int(dur * SR)) * amp


def _tone(freq, dur=6.0, amp=0.2):
    t = np.arange(int(dur * SR)) / SR
    return amp * np.sin(2 * np.pi * freq * t)


# ---------------------------------------------------------------------------
# master_score — the minimal-touch DSP cost
# ---------------------------------------------------------------------------
class TestMasterScore:
    def test_identical_is_zero_drift(self, tmp_path):
        raw = _wav(tmp_path, "raw.wav", _noise())
        s = master_score.score(raw, raw)
        # a file vs itself: no tone/air/crest drift at all
        assert s["airdev"] == 0.0
        assert s["tonedev"] == 0.0
        assert s["crest"] == s["crest_raw"]

    def test_harsher_candidate_scores_worse(self, tmp_path):
        base = _noise(seed=1)
        raw = _wav(tmp_path, "raw.wav", base)
        # a strong 5 kHz tone on top = a sharp resonant spike in the 2.2-13k harsh band
        harsh = _wav(tmp_path, "harsh.wav", base + _tone(5000, amp=0.5))
        s_clean = master_score.score(raw, raw)
        s_harsh = master_score.score(raw, harsh)
        assert s_harsh["harsh"] > s_clean["harsh"]
        assert s_harsh["score"] > s_clean["score"]

    def test_squashed_candidate_penalized_on_crest(self, tmp_path):
        base = _noise(seed=2, amp=0.3)
        raw = _wav(tmp_path, "raw.wav", base)
        squashed = _wav(tmp_path, "sq.wav", np.clip(base, -0.05, 0.05))  # crushed dynamics
        s_id = master_score.score(raw, raw)
        s_sq = master_score.score(raw, squashed)
        assert s_sq["crest"] < s_id["crest"]      # dynamics reduced
        assert s_sq["score"] > s_id["score"]      # and penalized for it


# ---------------------------------------------------------------------------
# auto_master — pure helpers (no models)
# ---------------------------------------------------------------------------
class TestAutoMasterHelpers:
    def test_znorm_standardizes(self):
        z = auto_master.znorm([1, 2, 3])
        assert abs(float(z.mean())) < 1e-9
        assert abs(float(z.std()) - 1.0) < 1e-6

    def test_znorm_constant_is_zeros(self):
        assert np.allclose(auto_master.znorm([5, 5, 5]), 0.0)

    def test_detect_tail_positive(self, tmp_path):
        body = _noise(dur=8.0, amp=0.2)
        tail = _noise(dur=4.0, seed=9, amp=0.0005)     # ~ -66 dB wash after the music
        p = _wav(tmp_path, "tail.wav", np.concatenate([body, tail]))
        info = auto_master.detect_tail(p)
        assert info is not None
        assert 7.5 < info["music_end"] < 8.7          # music ends ~8 s

    def test_detect_tail_none_when_no_tail(self, tmp_path):
        p = _wav(tmp_path, "notail.wav", _noise(dur=8.0, amp=0.2))
        assert auto_master.detect_tail(p) is None

    def test_bands_flags_boom(self, tmp_path):
        bassy = _wav(tmp_path, "bass.wav", _tone(200, amp=0.5) + _noise(amp=0.02))
        flat = _wav(tmp_path, "flat.wav", _noise(seed=3, amp=0.2))
        assert auto_master.bands(bassy)["boom"] > auto_master.bands(flat)["boom"] + 5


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
