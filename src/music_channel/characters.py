"""Single source of truth for a recurring character's personality, as consumed by CODE.

Each girl's `characters/<name>.md` sheet carries a fenced ```yaml "character profile" block of
flat `key: value` lines. This module pulls those values so her personality is managed in ONE
place (the .md) and reused everywhere:
  - `image_tags` -> appended to every image prompt by `art.py --character <name>`
  - `dj_voice` + `name` -> the YouTube description voice (`lyrics_llm._blurb_system`)
  - `hashtags` -> her personal YouTube hashtags, prepended ahead of the genre tags by
    `metadata.py --character <name>` (the girl is the brand, so her tags lead)

Edit a value in the sheet and every render / description reflects it -- no values are duplicated
in code. **Personality drives images + description text ONLY; it never touches music generation.**

Stdlib only (a tiny flat-key parser, NOT PyYAML) so `lyrics_llm` stays dep-free and `art.py`'s
cache-env import order is unaffected. The block is fenced as ```yaml purely so the sheet renders
nicely; we only read top-level `key: value` lines (values are single-line strings).
"""
import re
from functools import lru_cache
from pathlib import Path

CHARACTERS_DIR = Path(__file__).resolve().parents[2] / "characters"
_BLOCK = re.compile(r"```yaml\s*\n(.*?)```", re.DOTALL)
_SKIP = {"README.md", "CHARACTER_PLAYBOOK.md"}  # docs, not character sheets


def _parse(text: str) -> dict:
    """Return the first fenced ```yaml block that looks like a character profile (has
    image_tags or dj_voice), as a flat {key: value} dict. {} if none."""
    for block in _BLOCK.findall(text):
        rows: dict[str, str] = {}
        for line in block.splitlines():
            line = line.strip()
            if not line or line.startswith("#") or ":" not in line:
                continue
            key, val = line.split(":", 1)
            rows[key.strip()] = val.strip()
        if "image_tags" in rows or "dj_voice" in rows:
            return rows
    return {}


@lru_cache(maxsize=None)
def profile(name: str) -> dict:
    """Parsed character-profile block from `characters/<name>.md`. Raises KeyError if the
    sheet or its profile block is missing."""
    path = CHARACTERS_DIR / f"{name}.md"
    if not path.exists():
        raise KeyError(f"no character sheet at {path}")
    data = _parse(path.read_text(encoding="utf-8"))
    if not data:
        raise KeyError(f"{path} has no ```yaml character-profile block (need image_tags/dj_voice)")
    return data


def image_tags(name: str) -> str:
    """Scene-agnostic personality tags to append to every image prompt for this girl."""
    return profile(name).get("image_tags", "").strip()


def dj_voice(name: str) -> str:
    """Voice descriptor for her YouTube-description first-person blurb."""
    return profile(name).get("dj_voice", "").strip()


def hashtags(name: str) -> list[str]:
    """Her personal YouTube hashtag slugs (lowercased, deduped), e.g. ['mira', 'mirasmix'].
    [] if the sheet sets none. The girl is the brand: metadata prepends these ahead of the
    genre hashtags so they lead on every video she fronts."""
    raw = profile(name).get("hashtags", "")
    seen, out = set(), []
    for t in raw.split(","):
        slug = re.sub(r"[^a-z0-9]", "", t.strip().lower())
        if slug and slug not in seen:
            seen.add(slug)
            out.append(slug)
    return out


def render_recipe(name: str) -> dict:
    """Her locked render recipe for `art.py --character <name> --engine wai`:
    {lora_path, lora_scale, cfg, steps} parsed from the sheet's profile block. Returns {} if the
    sheet sets no `lora_path` (then --character only appends image_tags, the original behavior).
    Loading her LoRA at her scale is what makes --character render her as HERSELF, not just tagged."""
    p = profile(name)
    path = p.get("lora_path", "").strip()
    if not path:
        return {}
    recipe: dict = {"lora_path": path}
    if p.get("lora_scale", "").strip():
        recipe["lora_scale"] = float(p["lora_scale"])
    if p.get("cfg", "").strip():
        recipe["cfg"] = float(p["cfg"])
    if p.get("steps", "").strip():
        recipe["steps"] = int(p["steps"])
    return recipe


def display_name(name: str) -> str:
    """Her display name (the `name:` field; falls back to the capitalized slug)."""
    return profile(name).get("name", name.capitalize()).strip()


def available() -> list[str]:
    """Slugs of every character sheet that carries a profile block (for argparse choices)."""
    names = []
    for p in sorted(CHARACTERS_DIR.glob("*.md")):
        if p.name in _SKIP:
            continue
        if _parse(p.read_text(encoding="utf-8")):
            names.append(p.stem)
    return names
