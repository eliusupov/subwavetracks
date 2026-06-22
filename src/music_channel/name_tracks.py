"""Name mastered tracks with the local LLM, then rename + log them.

Renames output/<profile>_<seed>_master.wav to "<Name> [<profile>_<seed>].wav"
(keeping profile+seed so a track stays reproducible) and writes a mapping to
output/track_names.md. Unloads the LLM when done. Run with LM Studio serving.

`baked_*` profiles are SKIPPED by default: those are the profile baker's domain and
the baker names its own takes (pass --baked to include them, as the baker does). This
is why the orchestrator's naming pass leaves baked tracks alone without touching its
generation step.
"""
import argparse
import re
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from music_channel import lyrics_llm
from music_channel import name_registry
from music_channel import session

ROOT = Path(__file__).resolve().parents[2]
GENRES = ROOT / "config" / "genres"


def vibe_for(profile: str) -> str:
    f = GENRES / f"{profile}.yaml"
    if f.exists():
        c = yaml.safe_load(f.read_text(encoding="utf-8")) or {}
        return c.get("prompt_add") or c.get("music_prompt") or profile
    return profile.replace("_", " ")


def style_for(profile: str) -> str:
    """The genre style string (display_name) for naming — genre-aware titles. A naming
    session is one genre family (one LoRA per ACE call), so the first track's style covers
    the folder. Resolves base: inheritance for forks; falls back to the DnB default."""
    seen = set()
    name = profile
    while name and name not in seen:
        seen.add(name)
        f = GENRES / f"{name}.yaml"
        if not f.exists():
            break
        c = yaml.safe_load(f.read_text(encoding="utf-8")) or {}
        if c.get("display_name"):
            return c["display_name"]
        name = c.get("base")
    return "liquid drum and bass"


def sanitize(name: str) -> str:
    name = name.strip().strip('"').splitlines()[0].lower()
    name = re.sub(r"[^a-z0-9 \-]", "", name).strip()
    return name[:60] or "untitled"


_MAX_RETRIES = 20  # safety cap against infinite loops


def _resolve_names(
    tracks: list[tuple[str, str, Path]],
    used_names: set[str],
    style: str,
) -> list[str]:
    """Generate names, retrying only the conflicting slots until every name is
    unique across the registry and the current batch. Raises RuntimeError if
    still unresolved after _MAX_RETRIES attempts (rather than silently degrading)."""
    vibes = [vibe_for(profile) for profile, _seed, _path in tracks]
    raw: list[str | None] = lyrics_llm.generate_names(
        vibes,
        length_hint="mostly one word, two at most",
        style=style,
        exclude=used_names,
    )

    for attempt in range(_MAX_RETRIES):
        accepted: dict[int, str] = {}
        in_batch: set[str] = set()
        retry: list[int] = []

        for i, r in enumerate(raw):
            name = sanitize(r or "")
            if name and name not in used_names and name not in in_batch:
                accepted[i] = name
                in_batch.add(name)
            else:
                retry.append(i)

        if not retry:
            return [accepted[i] for i in range(len(tracks))]

        print(f"[name_registry] {len(retry)} conflict(s) — retrying slots {retry} (attempt {attempt + 1})")
        retry_raw = lyrics_llm.generate_names(
            [vibes[i] for i in retry],
            length_hint="mostly one word, two at most",
            style=style,
            exclude=used_names | in_batch,
        )
        for idx, r in zip(retry, retry_raw):
            raw[idx] = r

    raise RuntimeError(
        f"[name_registry] could not resolve unique names after {_MAX_RETRIES} attempts — "
        f"still conflicting: {[sanitize(raw[i] or '') for i in retry]}"
    )


def find_tracks(out_dir: Path, baked_only: bool) -> list[tuple[str, str, Path]]:
    """Mastered tracks to name, as (profile, seed, path). Handles both freshly
    mastered files and ones already named (so this script is re-runnable).

    `baked_only` partitions the folder: in baker mode we name ONLY `baked_*`
    profiles; in the normal (orchestrator) mode we name everything EXCEPT them."""
    tracks = []
    for f in sorted(out_dir.glob("*.wav")):
        m = re.search(r"\[(.+)_(\d+)\]\.wav$", f.name)          # already named
        if not m:
            m = re.match(r"(.+)_(\d+)_master\.wav$", f.name)    # fresh master
        if not m:
            continue
        profile = m.group(1)
        if profile.startswith("baker_"):                        # strip our own prefix
            profile = profile[len("baker_"):]
        if profile.startswith("baked_") != baked_only:
            continue
        tracks.append((profile, m.group(2), f))
    return tracks


def main(out_dir: Path, baked_only: bool = False) -> None:
    # Baker takes carry a `baker_` filename prefix and log to their own file, so
    # baker-produced names stay distinct from the orchestrator's.
    prefix = "baker_" if baked_only else ""
    log_name = "baker_track_names.md" if baked_only else "track_names.md"

    tracks = find_tracks(out_dir, baked_only)

    style = style_for(tracks[0][0]) if tracks else "liquid drum and bass"
    used_names = name_registry.load_names()
    if used_names:
        print(f"[name_registry] excluding {len(used_names)} previously used names")

    lyrics_llm.load_model()
    resolved = _resolve_names(tracks, used_names, style)
    lyrics_llm.unload_model()

    rows = []
    for (profile, seed, path), name in zip(tracks, resolved):
        new = path.with_name(f"{prefix}{name} [{profile}_{seed}].wav")
        if new != path:
            path.rename(new)
        rows.append((name, profile, seed, new.name))
        print(f"{profile:28s} -> {name}")

    volume = None  # caller can pass --volume in future; registry stores None for now
    name_registry.save_names([(name, profile, volume) for name, profile, _seed, _fn in rows])
    print(f"[name_registry] saved {len(rows)} names to registry")

    title = "Baker track names" if baked_only else "Track names"
    md = f"# {title}\n\n| Name | Profile | Seed | File |\n|------|---------|------|------|\n"
    for name, profile, seed, fn in rows:
        md += f"| {name} | {profile} | {seed} | {fn} |\n"
    (out_dir / log_name).write_text(md, encoding="utf-8")
    print(f"Wrote {out_dir / log_name} ({len(rows)} tracks)")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("dir", nargs="?", help="folder of mastered tracks (default: latest session)")
    ap.add_argument("--baked", action="store_true",
                    help="baker mode: name ONLY baked_* profiles, with a baker_ filename "
                         "prefix, logging to baker_track_names.md")
    args = ap.parse_args()
    target = Path(args.dir) if args.dir else (session.latest_session_dir() or (ROOT / "output"))
    main(target, baked_only=args.baked)
