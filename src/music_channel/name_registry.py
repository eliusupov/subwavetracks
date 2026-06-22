"""Persistent registry of every track name ever assigned.

Stored at output/track_names.db (SQLite, stdlib only) so it survives across
sessions and volumes. The exclusion set fed to the LLM grows with the channel
but stays queryable — no need to load thousands of names into a flat file.
"""
import sqlite3
from pathlib import Path

_DB = Path(__file__).resolve().parents[2] / "output" / "track_names.db"


def _conn() -> sqlite3.Connection:
    _DB.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(_DB)
    con.execute("""
        CREATE TABLE IF NOT EXISTS track_names (
            name     TEXT PRIMARY KEY,
            profile  TEXT,
            volume   INTEGER,
            added_at TEXT DEFAULT (datetime('now'))
        )
    """)
    con.commit()
    return con


def load_names() -> set[str]:
    """Return every name ever saved (sanitized lowercase strings)."""
    try:
        with _conn() as con:
            return {row[0] for row in con.execute("SELECT name FROM track_names")}
    except Exception as e:
        print(f"[name_registry] load failed, proceeding without exclusions: {e}")
        return set()


def save_names(rows: list[tuple[str, str, int | None]]) -> None:
    """Persist new names. Each row is (name, profile, volume).
    Silently ignores names that are already in the registry (UNIQUE constraint)."""
    try:
        with _conn() as con:
            con.executemany(
                "INSERT OR IGNORE INTO track_names (name, profile, volume) VALUES (?, ?, ?)",
                rows,
            )
    except Exception as e:
        print(f"[name_registry] save failed (names not persisted): {e}")
