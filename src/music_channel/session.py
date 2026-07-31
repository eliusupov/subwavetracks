"""Timestamped output session folders: output/YYYYMMDD_HHmmss/.

Each generation run writes into its own dated folder so batches never overwrite
each other and a session stays reproducible.
"""
from datetime import datetime
from pathlib import Path

OUTPUT = Path(__file__).resolve().parents[2] / "output"

# The pipeline is FLAC end to end (CLAUDE.md); .wav is legacy/hand-dropped. EVERY tracklist
# scan goes through audio_files() -- a bare glob("*.wav") silently yields an empty tracklist.
AUDIO_EXTS = ("*.flac", "*.wav")


def audio_files(d) -> list[Path]:
    """Every audio track in `d`, filename-sorted (NN-prefix order). Empty if `d` has none."""
    d = Path(d)
    return sorted(p for ext in AUDIO_EXTS for p in d.glob(ext))


def new_session_dir() -> Path:
    d = OUTPUT / datetime.now().strftime("%Y%m%d_%H%M%S")
    d.mkdir(parents=True, exist_ok=True)
    return d


def latest_session_dir() -> Path | None:
    """Most recent output/YYYYMMDD_HHmmss/ folder, or None if there are none."""
    dirs = [p for p in OUTPUT.glob("*")
            if p.is_dir() and len(p.name) == 15 and p.name[:8].isdigit()]
    return max(dirs, key=lambda p: p.name) if dirs else None
