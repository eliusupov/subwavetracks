"""Tests for src/music_channel/build_idle_video.py.

No ffmpeg, no RIFE, no GPU: the subprocess boundary is monkeypatched.
"""
import sys
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1] / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from music_channel import build_idle_video as biv

CLIPS = ["wind_rand_1_4k.mp4", "wind_rand_2_4k.mp4",
         "wink_flirty_1p0s_4k.mp4", "wink_flirty_1p0s_b_4k.mp4"]


@pytest.fixture()
def session(tmp_path, monkeypatch):
    """A session dir with cover + idle clips + one track, and every ffmpeg/RIFE call stubbed."""
    s = tmp_path / "sess"
    (s / "cover").mkdir(parents=True)
    (s / "cover/framed_cover.png").write_bytes(b"png")
    (s / "animation").mkdir()
    for c in CLIPS:
        (s / "animation" / c).write_bytes(b"mp4")
    (s / "tracklist").mkdir()
    for n in ("01 a.flac", "02 b.flac"):
        (s / "tracklist" / n).write_bytes(b"flac")

    calls = {"run": [], "rife": [], "final": []}
    monkeypatch.setattr(biv, "run", lambda cmd: (calls["run"].append(cmd),
                                                 Path(cmd[-1]).write_bytes(b"x"))[0])
    monkeypatch.setattr(biv, "dims", lambda p: (2930, 2160))
    monkeypatch.setattr(biv, "dur", lambda p: 60.0)
    monkeypatch.setattr(biv, "rife_to_fps", lambda f, fps, delivery=True: calls["rife"].append((Path(f).name, fps, delivery)))
    monkeypatch.setattr(biv.subprocess, "run", lambda cmd, **kw: calls["final"].append(cmd))
    return s, calls


# --- CLI ------------------------------------------------------------------

def test_session_songs_out_are_cli_args(session, monkeypatch):
    s, calls = session
    (s / "tracklist/mastered").mkdir()
    (s / "tracklist/mastered/01 m.flac").write_bytes(b"flac")
    biv.main(["--session", str(s), "--songs", "tracklist/mastered", "--out", "video/X.mp4"])
    assert calls["final"][0][-1] == str(s / "video/X.mp4")
    assert any("mastered" in str(a) for a in calls["final"][0])


def test_out_may_be_absolute(session, tmp_path):
    s, calls = session
    abs_out = tmp_path / "elsewhere/Y.mp4"
    biv.main(["--session", str(s), "--out", str(abs_out)])
    assert calls["final"][0][-1] == str(abs_out)


def test_default_session_is_mira_vol1():
    assert biv.DEFAULT_SESSION.name == "mira_vol1"


def test_default_fps_is_60():
    assert biv.FPS == 60


# --- RIFE pass ------------------------------------------------------------

def test_rife_runs_on_every_moving_segment(session):
    s, calls = session
    biv.main(["--session", str(s)])
    names = {n for n, _, _ in calls["rife"]}
    assert names == {"blink.mp4", "wink.mp4", "wind1.mp4", "wind2.mp4"}
    assert all(fps == 60 for _, fps, _ in calls["rife"])
    assert all(delivery is False for _, _, delivery in calls["rife"])   # mid-pipeline encode


def test_rife_skips_the_single_frame_static_open(session):
    s, calls = session
    biv.main(["--session", str(s)])
    assert "static1f.mp4" not in {n for n, _, _ in calls["rife"]}


def test_rife_includes_gaze_when_present(session):
    s, calls = session
    (s / "animation/eye_glance_4k.mp4").write_bytes(b"mp4")
    biv.main(["--session", str(s)])
    assert "gaze.mp4" in {n for n, _, _ in calls["rife"]}


def test_fps_flag_reaches_rife(session):
    s, calls = session
    biv.main(["--session", str(s), "--fps", "30"])
    assert all(fps == 30 for _, fps, _ in calls["rife"])


# --- encode flags ---------------------------------------------------------

def test_final_encode_is_10bit_60fps_hevc():
    cmd = biv.final_cmd("cover.png", ["a.flac", "b.flac"], "wt.mp4", "out.mp4")
    assert "yuv420p10le" in cmd
    assert "yuv420p" not in cmd                      # 8-bit must be gone
    assert cmd[cmd.index("-r") + 1] == "60"
    assert cmd[cmd.index("-g") + 1] == "120"         # 2 s GOP at 60 fps
    assert "libx265" in cmd and "hvc1" in cmd


def test_final_encode_keeps_audio_handling():
    cmd = biv.final_cmd("cover.png", ["a.flac", "b.flac"], "wt.mp4", "out.mp4")
    fc = cmd[cmd.index("-filter_complex") + 1]
    assert "acrossfade=d=0.25:c1=qsin:c2=qsin[aout]" in fc
    assert f"overlay={biv.WX}:{biv.WY}:shortest=0" in fc
    assert cmd[cmd.index("-b:a") + 1] == "320k"
    assert "-shortest" in cmd


def test_window_track_concat_is_60fps(session):
    s, calls = session
    biv.main(["--session", str(s)])
    concat = [c for c in calls["run"] if "concat" in c][0]
    assert concat[concat.index("-r") + 1] == "60"


# --- the safety asserts ---------------------------------------------------

def test_assert_fires_when_no_tracks(session):
    s, _ = session
    for f in (s / "tracklist").glob("*.flac"):
        f.unlink()
    with pytest.raises(AssertionError, match="no tracks"):
        biv.main(["--session", str(s)])


def test_assert_fires_when_cover_missing(session):
    s, _ = session
    (s / "cover/framed_cover.png").unlink()
    with pytest.raises(AssertionError, match="missing cover or idle clips"):
        biv.main(["--session", str(s)])


def test_assert_fires_when_idle_clips_missing(session):
    s, _ = session
    (s / "animation/wind_rand_1_4k.mp4").unlink()
    with pytest.raises(AssertionError, match="missing cover or idle clips"):
        biv.main(["--session", str(s)])


# --- schedule (pure) ------------------------------------------------------

def test_schedule_opens_on_the_static_frame():
    d = {"start": 0.04, "wind1": 4.0, "wind2": 4.0, "blink": 1.0, "wink": 1.0, "gaze": 1.0}
    assert biv.schedule(d, 60.0, has_gaze=True)[0] == "start"


def test_schedule_covers_the_mix_length():
    d = {"start": 0.04, "wind1": 4.0, "wind2": 4.0, "blink": 1.0, "wink": 1.0, "gaze": 1.0}
    order = biv.schedule(d, 300.0, has_gaze=True)
    assert sum(d[n] for n in order) >= 300.0


def test_schedule_omits_gaze_when_absent():
    d = {"start": 0.04, "wind1": 4.0, "wind2": 4.0, "blink": 1.0, "wink": 1.0}
    assert "gaze" not in biv.schedule(d, 300.0, has_gaze=False)
