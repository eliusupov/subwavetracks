"""Single source of truth for a recurring character's personality, as consumed by CODE.

Each girl's `docs/characters/<name>.md` sheet carries a fenced ```yaml "character profile" block of
flat `key: value` lines. This module pulls those values so her personality is managed in ONE
place (the .md) and reused everywhere:
  - `image_tags` -> appended to every image prompt by `art.py --character <name>`
  - `dj_voice` + `name` -> the voice the agent writes the YouTube description blurb in
  - `hashtags` -> her personal YouTube hashtags, prepended ahead of the genre tags by
    `metadata.py --character <name>` (the girl is the brand, so her tags lead)

Edit a value in the sheet and every render / description reflects it -- no values are duplicated
in code. **Personality drives images + description text ONLY; it never touches music generation.**

Stdlib only (a tiny flat-key parser, NOT PyYAML) so this module stays dep-free and `art.py`'s
cache-env import order is unaffected. The block is fenced as ```yaml purely so the sheet renders
nicely; we only read top-level `key: value` lines (values are single-line strings).
"""
import re
from functools import cache
from pathlib import Path

CHARACTERS_DIR = Path(__file__).resolve().parents[2] / "docs" / "characters"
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


@cache
def profile(name: str) -> dict:
    """Parsed character-profile block from `docs/characters/<name>.md`. Raises KeyError if the
    sheet or its profile block is missing."""
    path = CHARACTERS_DIR / f"{name}.md"
    if not path.exists():
        raise KeyError(f"no character sheet at {path}")
    data = _parse(path.read_text(encoding="utf-8"))
    if not data:
        raise KeyError(f"{path} has no ```yaml character-profile block (need image_tags/dj_voice)")
    return data


def _field(name: str, key: str, persona: str = "") -> str:
    """Resolve a profile field, honoring a persona. A girl may carry persona presets as
    `<key>_<persona>` rows (e.g. `image_tags_nadia`); the unsuffixed `<key>` is her DEFAULT/base
    persona (the stage self). `persona` -> try `<key>_<persona>` first, fall back to base."""
    p = profile(name)
    if persona:
        v = p.get(f"{key}_{persona}")
        if v is not None:
            return v.strip()
    return p.get(key, "").strip()


def personas(name: str) -> list[str]:
    """Persona suffixes defined in her sheet (e.g. ['nadia']). The base/unsuffixed fields are her
    default persona (not listed). Used by `art.py --persona` to validate the request."""
    p = profile(name)
    out = set()
    for k in p:
        for base in ("image_tags", "image_negatives", "dj_voice", "name"):
            if k.startswith(base + "_"):
                out.add(k[len(base) + 1:])
    return sorted(out)


def image_tags(name: str, persona: str = "") -> str:
    """Scene-agnostic personality tags to append to every image prompt for this girl (her
    `persona` preset if given, else her base/stage tags)."""
    return _field(name, "image_tags", persona)


def image_negatives(name: str, persona: str = "") -> str:
    """Her standing NEGATIVE defaults, merged into every `art.py --character <name>` render
    (ahead of the engine defaults, behind the forced SFW block, so the per-girl ones survive the
    77-token CLIP cap). Keep SHORT and only what the global defaults DON'T already cover -- e.g.
    keep-her-haircolor, her build, brightness control (age safety is GLOBAL, not here). Honors
    `persona`. '' if unset."""
    return _field(name, "image_negatives", persona)


def dj_voice(name: str, persona: str = "") -> str:
    """Voice descriptor for her YouTube-description first-person blurb (her `persona` preset if
    given, else her base/stage voice)."""
    return _field(name, "dj_voice", persona)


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


def display_name(name: str, persona: str = "") -> str:
    """Her display name (the `name:` field; persona variant `name_<persona>` if given; falls back
    to the capitalized slug)."""
    return _field(name, "name", persona) or profile(name).get("name", name.capitalize()).strip()


def available() -> list[str]:
    """Slugs of every character sheet that carries a profile block (for argparse choices)."""
    names = []
    for p in sorted(CHARACTERS_DIR.glob("*.md")):
        if p.name in _SKIP:
            continue
        if _parse(p.read_text(encoding="utf-8")):
            names.append(p.stem)
    return names


if __name__ == "__main__":
    # Self-check against the real sheets. Nadia has no personas (one person, base only); the resolver
    # must still load her base fields and fall back cleanly on an unknown persona.
    assert "nadia" in available(), f"nadia sheet not found: {available()}"
    assert display_name("nadia") == "Nadia", display_name("nadia")
    assert image_negatives("nadia"), "nadia base image_negatives missing"
    # unknown persona falls back to base
    assert image_tags("nadia", "bogus") == image_tags("nadia"), "unknown persona should fall back"
    assert display_name("nadia", "bogus") == "Nadia", "unknown persona name should fall back"
    # every girl carries her identity scaffold (trigger first) in image_tags -- see CHARACTER_PLAYBOOK
    for who, trigger in (("mira", "bwtgirl"), ("nadia", "nvgirl")):
        assert image_tags(who).startswith(trigger), f"{who} image_tags must lead with {trigger}"
    print("characters.py self-check OK")
