"""Guard the FLAC-end-to-end tracklist scan (CLAUDE.md): a bare glob("*.wav") silently
yields an empty tracklist. Everything that scans a track folder goes through
session.audio_files."""
import re
from pathlib import Path

from music_channel.session import audio_files

SRC = Path(__file__).resolve().parents[1] / "src" / "music_channel"


def test_audio_files_finds_flac_and_wav_in_filename_order(tmp_path):
    for n in ["02 b.wav", "01 a.flac", "03 c.flac", "notes.txt"]:
        (tmp_path / n).touch()
    assert [p.name for p in audio_files(tmp_path)] == ["01 a.flac", "02 b.wav", "03 c.flac"]


def test_audio_files_empty_dir(tmp_path):
    assert audio_files(tmp_path) == []


def test_no_module_globs_wav_only():
    # A *.wav glob is only the bug the guard targets when the file is otherwise FLAC-blind.
    # A file that also globs *.flac (input scan covering both), or uses ".flac"/audio_files
    # anywhere (cleanup of its own wav-only output, alongside a flac-aware input path), knows
    # about FLAC and isn't the "silently yields an empty tracklist" failure mode.
    # ponytail: substring check, not AST-aware — a file could dodge this with an unrelated
    # ".flac" comment. Upgrade to parsing glob() call sites if that ever produces a false pass.
    bad = []
    for p in SRC.rglob("*.py"):
        if p.name == "session.py":
            continue
        text = p.read_text(encoding="utf-8")
        if re.search(r"glob\([^)]*\*\.wav", text) and ".flac" not in text and "audio_files" not in text:
            bad.append(p.name)
    assert not bad, f"use session.audio_files (flac + wav), not a bare *.wav glob: {bad}"
