"""Name mastered tracks (agent-written titles + a deterministic fallback), then rename + log.

Renames output/<profile>_<seed>_master.wav to "<Name>.wav" and writes a mapping (name,
profile, seed) to output/track_names.md — that log is the reproducibility record now, not
the filename. Vocal tracks take their agent-written lyric title; instrumentals (and any
collided slot) get a deterministic vibe+seed name. No local LLM.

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
from music_channel import name_registry, session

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


def _fallback_name(profile: str, seed: str, taken: set[str]) -> str:
    """Deterministic, LLM-free name for an instrumental (or a vocal slot whose agent-written
    candidates all collided): the genre vibe's first word + the track's unique seed tail,
    deduped against everything taken. The seed makes collisions essentially impossible."""
    words = sanitize(vibe_for(profile)).split()
    base = words[0] if words else "track"
    name = f"{base}-{seed[-4:]}"
    i = 0
    while name in taken:
        i += 1
        name = f"{base}-{seed[-4:]}-{i}"
    return name


def _resolve_names(
    tracks: list[tuple[str, str, Path]],
    used_names: set[str],
    candidates: list[list[str]],
) -> list[str]:
    """Name every track uniquely across the registry and the current batch — NO local LLM.

    `candidates` is aligned to `tracks`: each entry is a list of agent-written, lyrics-derived
    title candidates (best-first) for a vocal track, or [] for an instrumental. Vocal tracks
    take the first candidate still free in the registry (honoring the words the song sings);
    instrumentals and exhausted-candidate slots get a deterministic `_fallback_name`.

    Why a LIST of candidates and not one title: `name_registry` rejects any name already used
    on a past track, so a single suggestion would collide often enough to drop good vocal
    tracks onto vibe+seed fallback names. FOUR is the number the lyric output contract asks
    for (`lyrics/GUIDELINE_PROMPT.md`) — enough headroom that a real collision is rare."""
    accepted: list[str] = []
    in_batch: set[str] = set()
    for cands, (profile, seed, _path) in zip(candidates, tracks, strict=False):
        chosen = next(
            (s for c in cands
             if (s := sanitize(c)) and s not in used_names and s not in in_batch),
            None,
        )
        if not chosen:
            chosen = _fallback_name(profile, seed, used_names | in_batch)
        accepted.append(chosen)
        in_batch.add(chosen)
    return accepted


def find_tracks(out_dir: Path, baked_only: bool) -> list[tuple[str, str, Path]]:
    """Freshly mastered tracks to name, as (profile, seed, path). Once renamed to "<Name>.ext"
    a file no longer matches (no `_master` suffix) so a re-run naturally skips it.

    `baked_only` partitions the folder: in baker mode we name ONLY `baked_*`
    profiles; in the normal (orchestrator) mode we name everything EXCEPT them."""
    tracks = []
    for f in sorted([*out_dir.glob("*.flac"), *out_dir.glob("*.wav")]):   # flac (new) + wav (legacy)
        m = re.match(r"(.+)_(\d+)_master\.(?:wav|flac)$", f.name)  # fresh master
        if not m:
            continue
        profile = m.group(1)
        if profile.startswith("baker_"):                        # strip our own prefix
            profile = profile[len("baker_"):]
        if profile.startswith("baked_") != baked_only:
            continue
        tracks.append((profile, m.group(2), f))
    return tracks


def _title_candidates(out_dir: Path, profile: str, seed: str) -> list[str]:
    """Lyrics-derived title candidates ace15.generate_one dropped beside a vocal track
    (`<profile>_<seed>.lyrictitle`, one per line, best first). [] for instrumentals / absent.

    The sidecar exists because naming runs in a LATER process than generation: the titles are
    written together with the lyrics they describe (the `=== TITLES ===` block of the lyric
    output contract, before `=== LYRICS ===`), so a title reflects what that song is ABOUT —
    evocative of its theme, not a phrase lifted verbatim (user pref 2026-06-22). Titles are
    parsed out and persisted at generation time, BEFORE the lyrics value is reassigned to the
    chosen arc string; a past bug (`{k: (v or FALLBACK_LYRICS) ...}` applied to the whole
    reply dict) turned an empty titles list into fallback lyric TEXT, so arcs and titles are
    kept as separate values on purpose. Sidecars are deleted once naming consumes them."""
    f = out_dir / f"{profile}_{seed}.lyrictitle"
    if not f.exists():
        return []
    return [ln.strip() for ln in f.read_text(encoding="utf-8").splitlines() if ln.strip()]


def main(out_dir: Path, baked_only: bool = False) -> None:
    # Baker takes carry a `baker_` filename prefix and log to their own file, so
    # baker-produced names stay distinct from the orchestrator's.
    prefix = "baker_" if baked_only else ""
    log_name = "baker_track_names.md" if baked_only else "track_names.md"

    tracks = find_tracks(out_dir, baked_only)

    used_names = name_registry.load_names()
    if used_names:
        print(f"[name_registry] excluding {len(used_names)} previously used names")

    # Vocal tracks carry lyrics-derived title candidates (written at generation); prefer those so
    # the name reflects what the song sings. Instrumentals have none and get vibe-based names.
    candidates = [_title_candidates(out_dir, profile, seed) for profile, seed, _ in tracks]

    resolved = _resolve_names(tracks, used_names, candidates)

    rows = []
    for (profile, seed, path), name in zip(tracks, resolved, strict=False):
        new = path.with_name(f"{prefix}{name}{path.suffix}")  # keep src fmt (flac new / wav legacy)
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

    # The title candidates were intermediate inputs to naming — drop them now they're consumed.
    for f in out_dir.glob("*.lyrictitle"):
        f.unlink()


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("dir", nargs="?", help="folder of mastered tracks (default: latest session)")
    ap.add_argument("--baked", action="store_true",
                    help="baker mode: name ONLY baked_* profiles, with a baker_ filename "
                         "prefix, logging to baker_track_names.md")
    args = ap.parse_args()
    target = Path(args.dir) if args.dir else (session.latest_session_dir() or (ROOT / "output"))
    main(target, baked_only=args.baked)
