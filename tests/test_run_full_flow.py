"""Tests for src/music_channel/run_full_flow.py pure helpers.

pick_title (deterministic theme pick), token_ok (non-interactive token check) and build_cover
(agent-written prompt → gen_image.py). No subprocess dispatch, no GPU, no browser, no LM Studio.
"""
import json
import sys
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from music_channel import run_full_flow as rff

# ---------------------------------------------------------------------------
# pick_title  — deterministic theme word from the meta profile
# ---------------------------------------------------------------------------

class TestPickTitle:
    def test_deterministic_for_same_volume(self):
        # same volume → same title every time (seeded by volume)
        assert rff.pick_title(1) == rff.pick_title(1)
        assert rff.pick_title(7) == rff.pick_title(7)

    def test_returns_nonempty_string(self):
        assert isinstance(rff.pick_title(3), str)
        assert len(rff.pick_title(3)) > 0

    def test_falls_back_when_profile_missing(self, monkeypatch, tmp_path):
        # point GENRES at an empty dir → OSError path → "Night Drive" fallback
        monkeypatch.setattr(rff, "GENRES", tmp_path)
        assert rff.pick_title(1) == "Night Drive"

    def test_title_is_from_profile_themes(self):
        # the real liquid_dnb profile defines a themes list; the pick must be one of them
        import yaml
        cfg = yaml.safe_load((rff.GENRES / f"{rff.META_PROFILE}.yaml").read_text(encoding="utf-8"))
        themes = cfg.get("themes")
        if themes:  # only assert if the profile actually has themes
            assert rff.pick_title(2) in themes


# ---------------------------------------------------------------------------
# token_ok  — non-interactive upload-token gate
# ---------------------------------------------------------------------------

class TestTokenOk:
    def test_returns_false_when_no_token(self, monkeypatch, tmp_path):
        monkeypatch.setattr(rff, "TOKEN_FILE", tmp_path / "nonexistent.json")
        msgs = []
        assert rff.token_ok(msgs.append) is False

    def test_never_raises_on_bad_token(self, monkeypatch, tmp_path):
        bad = tmp_path / "token.json"
        bad.write_text("{ not valid json", encoding="utf-8")
        monkeypatch.setattr(rff, "TOKEN_FILE", bad)
        msgs = []
        # should swallow the parse error and return False, emitting a note
        result = rff.token_ok(msgs.append)
        assert result is False
        assert any("token check failed" in m for m in msgs)


# ---------------------------------------------------------------------------
# build_cover  — agent-written prompt -> gen_image.py (no LM Studio, no GPU)
# ---------------------------------------------------------------------------

class TestBuildCover:
    """The cover stage must render the CALLER's prompt through gen_image.py. It used to call a
    local text LLM (QWOPUS on LM Studio) to write the prompt and vision-QC the renders, which
    aborted the whole flow since no such server exists (CLAUDE.md: no local text LLM)."""

    def _fake_run(self, calls, make_image=True):
        def _run(cmd, emit, timeout):
            calls.append(cmd)
            params = json.loads(Path(cmd[cmd.index("--params-file") + 1]).read_text(encoding="utf-8"))
            if make_image:
                Path(params["jobs"][0]["out"]).write_bytes(b"png")
            return None
        return _run

    def test_dispatches_through_gen_image_with_the_given_prompt(self, monkeypatch, tmp_path):
        calls = []
        monkeypatch.setattr(rff, "_run", self._fake_run(calls))
        out = rff.build_cover(tmp_path / "cover", "one anime girl, neon rain", print)

        assert out == tmp_path / "cover" / "candidate.png"
        assert out.exists()
        assert len(calls) == 1
        assert calls[0][1].endswith("gen_image.py")   # the mandated image entry point
        params = json.loads((tmp_path / "cover" / "gen_image_params.json").read_text(encoding="utf-8"))
        assert params["jobs"][0]["prompt"] == "one anime girl, neon rain"
        assert params["render_res"] == f"{rff.COVER_W}x{rff.COVER_H}"
        # the prompt is archived next to the render for reproducibility
        assert (tmp_path / "cover" / "prompt.txt").read_text(encoding="utf-8").strip() == \
            "one anime girl, neon rain"

    def test_character_renders_on_her_locked_recipe(self, monkeypatch, tmp_path):
        monkeypatch.setattr(rff, "_run", self._fake_run([]))
        rff.build_cover(tmp_path / "cover", "she leans on the rail", print, character="mira")
        params = json.loads((tmp_path / "cover" / "gen_image_params.json").read_text(encoding="utf-8"))
        assert params["character"] == "mira"
        assert params["engine"] == "wai"   # her LoRA engine, not the generic sdxl

    def test_returns_none_when_no_image_lands(self, monkeypatch, tmp_path):
        monkeypatch.setattr(rff, "_run", self._fake_run([], make_image=False))
        msgs = []
        assert rff.build_cover(tmp_path / "cover", "p", msgs.append) is None
        assert any("FAILED: cover image" in m for m in msgs)

    def test_refuses_an_empty_prompt_instead_of_writing_one(self, monkeypatch, tmp_path):
        # a params file from before --cover-prompt existed: fail loudly, never invent the prompt
        calls = []
        monkeypatch.setattr(rff, "_run", self._fake_run(calls))
        msgs = []
        assert rff.build_cover(tmp_path / "cover", None, msgs.append) is None
        assert calls == []
        assert any("no cover prompt" in m for m in msgs)

    def test_no_lm_studio_text_llm_chain_left(self):
        # the dead QWOPUS prompt/vision modules are gone; nothing may import them back
        assert not hasattr(rff, "auto_cover")
        assert not hasattr(rff, "lyrics_llm")
        assert not (Path(rff.__file__).parent / "auto_cover.py").exists()
        assert not (Path(rff.__file__).parent / "lyrics_llm.py").exists()


# ---------------------------------------------------------------------------
# Module config sanity
# ---------------------------------------------------------------------------

class TestConfig:
    def test_meta_profile_defined(self):
        assert hasattr(rff, "META_PROFILE")
        assert isinstance(rff.META_PROFILE, str)

    def test_upload_scopes_defined(self):
        assert hasattr(rff, "UPLOAD_SCOPES")


# ---------------------------------------------------------------------------
# _finish  — the video stage must NOT reach video.py unless --still-video
# ---------------------------------------------------------------------------

class TestFinishVideoStage:
    """CLAUDE.md hard rule: a shipping mix video is built by the compose-video path, never by
    video.py. _finish predates the rule and used to shell out to video.py on every assemble/remix
    run; now it stops at the cover unless the caller explicitly opts into the still-image
    experiment build."""

    def _fake_run(self, calls):
        """Stand-in for _run: records the command and materializes its --out file."""
        def _run(cmd, emit, timeout):
            calls.append([str(c) for c in cmd])
            if "--out" in cmd:
                out = Path(cmd[cmd.index("--out") + 1])
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_bytes(b"x")
            return type("R", (), {"returncode": 0, "stdout": ""})()
        return _run

    def _finish(self, monkeypatch, tmp_path, params):
        calls = []
        monkeypatch.setattr(rff, "_run", self._fake_run(calls))
        monkeypatch.setattr(rff, "token_ok", lambda emit: False)   # never touch the network
        msgs = []
        out = rff._finish(["a.flac"], tmp_path / "cover.png", tmp_path, 1, params, msgs.append)
        return out, calls, msgs

    def test_default_stops_before_video_py(self, monkeypatch, tmp_path):
        out, calls, msgs = self._finish(monkeypatch, tmp_path, {"privacy": "private"})
        scripts = [c[1] for c in calls]
        assert not any(s.endswith("video.py") for s in scripts)      # the hard rule
        assert not any(s.endswith("metadata.py") for s in scripts)   # needs the mp4
        assert any(s.endswith("cover_art.py") for s in scripts)      # the frame IS still built
        assert out == tmp_path / "videos" / "SubWaveTracks_Vol1_cover.png"
        assert any("compose-video" in m for m in msgs)

    def test_still_video_opts_into_the_experiment_build(self, monkeypatch, tmp_path):
        out, calls, _ = self._finish(monkeypatch, tmp_path,
                                     {"privacy": "private", "still_video": True})
        scripts = [c[1] for c in calls]
        assert any(s.endswith("video.py") for s in scripts)
        assert any(s.endswith("metadata.py") for s in scripts)
        assert out == tmp_path / "videos" / "SubWaveTracks_Vol1.mp4"
