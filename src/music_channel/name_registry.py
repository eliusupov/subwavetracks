"""Persistent registry of every track name ever assigned.

Stored at output/track_names.json (stdlib json) so it survives across sessions and
volumes and stays greppable by hand. The exclusion set is a few hundred short strings
at channel scale — a dict keyed by name gives the old SQLite PRIMARY KEY's
insert-or-ignore semantics for free, with no schema and no db file to open.

ponytail: whole-file rewrite on every save. Fine to thousands of names; if this ever
grows past that, append-only JSONL is the upgrade path, not a database.
"""
import json
from datetime import datetime
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "output" / "track_names.json"


def _load() -> dict:
    if not _PATH.exists():
        return {}
    with _PATH.open(encoding="utf-8") as fh:
        return json.load(fh)


def load_names() -> set[str]:
    """Return every name ever saved (sanitized lowercase strings)."""
    try:
        return set(_load())
    except Exception as e:
        print(f"[name_registry] load failed, proceeding without exclusions: {e}")
        return set()


def save_names(rows: list[tuple[str, str, int | None]]) -> None:
    """Persist new names. Each row is (name, profile, volume).
    Silently ignores names that are already in the registry."""
    try:
        data = _load()
        now = datetime.now().isoformat(sep=" ", timespec="seconds")
        for name, profile, volume in rows:
            data.setdefault(name, {"profile": profile, "volume": volume, "added_at": now})
        _PATH.parent.mkdir(parents=True, exist_ok=True)
        with _PATH.open("w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=1, ensure_ascii=False)
    except Exception as e:
        print(f"[name_registry] save failed (names not persisted): {e}")
