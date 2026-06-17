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
import random
import re
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from music_channel import lyrics_llm
from music_channel import session

ROOT = Path(__file__).resolve().parents[2]
GENRES = ROOT / "config" / "genres"

# Fraction of titles that should be short (1-2 words) for variety; the rest 2-4.
SHORT_FRACTION = 0.4


def vibe_for(profile: str) -> str:
    f = GENRES / f"{profile}.yaml"
    if f.exists():
        c = yaml.safe_load(f.read_text(encoding="utf-8")) or {}
        return c.get("prompt_add") or c.get("music_prompt") or profile
    return profile.replace("_", " ")


def sanitize(name: str) -> str:
    name = name.strip().strip('"').splitlines()[0].lower()
    name = re.sub(r"[^a-z0-9 \-]", "", name).strip()
    return name[:60] or "untitled"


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

    lyrics_llm.load_model()
    rows = []
    for profile, seed, path in find_tracks(out_dir, baked_only):
        # Deterministic per-seed length bucket so ~SHORT_FRACTION come out short.
        short = random.Random(int(seed)).random() < SHORT_FRACTION
        length_hint = "exactly 1 or 2 words" if short else "2 to 4 words"
        name = sanitize(
            lyrics_llm.generate_name(vibe_for(profile), seed=int(seed), length_hint=length_hint)
            or profile
        )
        new = path.with_name(f"{prefix}{name} [{profile}_{seed}].wav")
        if new != path:
            path.rename(new)
        rows.append((name, profile, seed, new.name))
        print(f"{profile:28s} ({'short' if short else 'long '}) -> {name}")

    lyrics_llm.unload_model()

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
