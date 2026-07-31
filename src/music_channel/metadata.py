"""Generate the YouTube title and description (tracklist + tags) for a compiled
mix video — Module D / PLAN.md Phase 5.

Reuses ffprobe_util.py's exact crossfade timestamp math (imports its helpers, so the
tracklist here can never drift from the actual rendered video) and pulls genre
metadata (moods/themes/hashtags/title_template) from each track's profile via
profiles.load_genre. The title is templated (Jinja2: profile's `title_template`
+ a sampled mood/theme — deterministic, no LLM needed); the tracklist and tags
are fully deterministic too. The evocative intro paragraph is written by the
driving agent (Claude Code) and passed in via `--blurb-file`; without it a plain
deterministic fallback blurb is used. No local LLM.

Usage (same track list + crossfade used to compile the mix video, plus its --out path):
  D:/ai-music/.venv/Scripts/python.exe src/music_channel/metadata.py \
      --out videos/Liquid_DnB_Mix_Vol1.mp4 --volume 1 [--crossfade 0.25] [--seed N] \
      [--character mira] [--blurb-file blurb.txt] \
      "Track A [profile_seed].wav" "Track B [...].wav" ...
"""
import argparse
import random
import re
import sys
import zlib
from datetime import datetime
from pathlib import Path

import jinja2

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from music_channel import characters
from music_channel import profiles as profiles_mod
from music_channel.ffprobe_util import CROSSFADE_SEC, _duration, _ffprobe, _fmt, _title

TRACK_RE = re.compile(r"\[(.+)_(\d+)\]\.(?:wav|flac)$")

DEFAULT_TITLE_TEMPLATE = "{{ display_name }} Mix — {{ usecase }} | {{ character }}'s Mix Vol {{ volume }}"
# Un-migrated fallback (no usecase_pool on the profile) = the old girl-fronted format, so a new
# genre added without T2's keyword pool still renders a sane title instead of crashing on {{ usecase }}.
OLD_BRAND_FIRST_TEMPLATE = "{{ character }}'s Mix | {{ display_name }} | Vol {{ volume }}"
TITLE_LEN_SOFT_CAP = 70
FALLBACK_MOODS = ["Atmospheric", "Late Night", "Soulful"]
FALLBACK_THEMES = ["Night Drive", "City Lights", "Deep Space"]
KOFI_URL = "https://ko-fi.com/subwavetracks"
SUBSCRIBE_NOTE = "Subscribe if you enjoyed!"
SUPPORT_NOTE = f"Support the channel: {KOFI_URL}"


def _profile_of(path: Path) -> str | None:
    m = TRACK_RE.search(path.name)
    return m.group(1) if m else None


def _dedup(items: list[str]) -> list[str]:
    seen, out = set(), []
    for it in items:
        if it not in seen:
            seen.add(it)
            out.append(it)
    return out


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", text.lower())


def _hashtags_for(genre: dict) -> list[str]:
    """Curated `hashtags:` field if the profile sets one, else auto-slugged."""
    tags = genre.get("hashtags")
    if tags:
        return [str(t).lower() for t in tags]
    display = genre.get("display_name", genre.get("name", ""))
    auto = [_slug(display)] + [_slug(m) for m in (genre.get("moods") or [])[:2]]
    return [t for t in auto if t]


def collect_track_meta(tracks: list[Path]) -> list[dict]:
    return [{"path": t, "title": _title(t), "profile": _profile_of(t)} for t in tracks]


def aggregate_profiles(track_meta: list[dict]) -> tuple[dict, list[dict]]:
    """Load each distinct profile's genre yaml. Returns (primary genre, all genres)."""
    seen, genres = [], []
    for tm in track_meta:
        p = tm["profile"]
        if not p or p in seen:
            continue
        seen.append(p)
        try:
            genres.append(profiles_mod.load_genre(p))
        except FileNotFoundError:
            print(f"[metadata] profile '{p}' not found, skipping its metadata")
    if not genres:
        sys.exit("[metadata] none of the given tracks resolved to a known profile "
                  "(expected filenames like 'Name [profile_seed].wav')")
    return genres[0], genres


def render_title(primary: dict, moods: list[str], themes: list[str], rng: random.Random,
                  volume: int | None = None, theme_override: str | None = None,
                  character: str | None = None) -> tuple[str, str | None]:
    """Returns (title, usecase) -- usecase is None for un-migrated profiles (no usecase_pool),
    which fall back to the old brand-first title (T1.3)."""
    mood = rng.choice(moods or FALLBACK_MOODS)
    # theme doubles as the "mix name" in the title; an override lets run_full_flow pin it
    # to the SAME theme the cover frame's big title uses, so video + thumbnail agree.
    theme = theme_override or rng.choice(themes or FALLBACK_THEMES)
    display = primary.get("display_name", primary.get("name", "Drum & Bass"))
    usecase_pool = primary.get("usecase_pool")
    usecase = rng.choice(usecase_pool) if usecase_pool else None
    tmpl = (primary.get("title_template") or DEFAULT_TITLE_TEMPLATE) if usecase_pool else OLD_BRAND_FIRST_TEMPLATE
    # A genre can be fronted by more than one girl (e.g. liquid_dnb), so a hardcoded girl's name
    # in a genre's title_template is wrong -- templates should use {{ character }} and this passes
    # whichever girl actually fronts THIS run (falls back to "Mix" if none given).
    title = jinja2.Template(tmpl).render(mood=mood, theme=theme, display_name=display, volume=volume,
                                          character=character or "Mix", usecase=usecase)
    if len(title) > TITLE_LEN_SOFT_CAP:
        print(f"[metadata] warning: title is {len(title)} chars (>{TITLE_LEN_SOFT_CAP}), "
              f"may truncate in search results: {title!r}")
    return title, usecase


def build_tracklist(track_meta: list[dict], durs: list[float], xfade: float) -> tuple[list[str], str]:
    """Per-track start timestamps, crossfade-adjusted exactly like the mix video compile."""
    lines, t = [], 0.0
    for i, (tm, d) in enumerate(zip(track_meta, durs, strict=False)):
        lines.append(f"{_fmt(t)} {tm['title']}")
        t += d - (xfade if i < len(durs) - 1 else 0.0)
    return lines, _fmt(t)


def build_tags(primary: dict, moods: list[str], themes: list[str], usecase: str | None = None) -> list[str]:
    """Broader keyword phrases for YouTube Studio's Tags box (distinct from hashtags)."""
    display = primary.get("display_name", primary.get("name", "music"))
    bpm_range = primary.get("bpm_range")
    tags = [display.lower(), f"{display.lower()} mix", f"{display.lower()} mix {datetime.now().year}"]
    tags += _hashtags_for(primary)   # the genre's own curated keyword seeds
    if "drum" in display.lower() or "bass" in display.lower():   # DnB-only SEO phrases
        tags += ["dnb mix", "drum and bass mix", "liquid drum and bass"]
        if bpm_range:
            tags.append(f"{int(bpm_range[0])} bpm dnb")
    tags += [m.lower() for m in moods[:6]]
    tags += [t.lower() for t in themes[:6]]
    if usecase:   # T4: use-case search phrases go in AFTER genre seeds so those never get crowded out
        tags += [f"{display.lower()} mix for {usecase.lower()}", f"music for {usecase.lower()}"]
    return _dedup(tags)[:25]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", required=True, help="path of the compiled (or to-be-compiled) mp4")
    ap.add_argument("--crossfade", type=float, default=CROSSFADE_SEC,
                    help="must match the crossfade used to compile the mix video")
    ap.add_argument("--seed", type=int, default=None,
                    help="title mood/theme pick + blurb seed (default: stable from --out)")
    ap.add_argument("--volume", type=int, required=True,
                    help="volume number for the title (e.g. 1 -> '... | Vol 1'), same as cover_art.py's --volume")
    ap.add_argument("--title-theme", default=None,
                    help="pin the title's theme/'mix name' (matches cover_art.py's --title)")
    ap.add_argument("--blurb-file", default=None, dest="blurb_file",
                    help="use this file's text as the description blurb (agent-written). "
                         "Omitted → a plain deterministic fallback blurb.")
    ap.add_argument("--character", default=None,
                    help="featured cover girl (e.g. 'mira'); prepends her personal hashtags "
                         "(#mira #mirasmix) ahead of the genre tags — the girl is the brand")
    ap.add_argument("--genre", default=None,
                    help="force the genre profile (e.g. 'citypop') as the metadata source, instead "
                         "of detecting it per-track from filenames. Use when track filenames don't "
                         "carry a resolvable [profile_seed] tag (e.g. curated/renamed tracklists).")
    ap.add_argument("tracks", nargs="+")
    args = ap.parse_args()

    out = Path(args.out)
    tracks = [Path(t) for t in args.tracks]
    seed = args.seed if args.seed is not None else zlib.crc32(out.name.encode())
    rng = random.Random(seed)

    track_meta = collect_track_meta(tracks)
    if args.genre:
        primary = profiles_mod.load_genre(args.genre)
        genres = [primary]
    else:
        primary, genres = aggregate_profiles(track_meta)
    moods = _dedup([m for g in genres for m in (g.get("moods") or [])])
    themes = _dedup([t for g in genres for t in (g.get("themes") or [])])
    # The girl is the brand: her personal tags (#mira #mirasmix) lead, ahead of the genre tags,
    # so they survive the 12-tag cap and show first on the video.
    char_tags = characters.hashtags(args.character) if args.character else []
    hashtags = _dedup(char_tags + [h for g in genres for h in _hashtags_for(g)])[:12]

    fp = _ffprobe()
    durs = [_duration(fp, tm["path"]) for tm in track_meta]
    tracklist_lines, total = build_tracklist(track_meta, durs, args.crossfade)

    char_display = characters.display_name(args.character) if args.character else None
    title, usecase = render_title(primary, moods, themes, rng, volume=args.volume,
                                   theme_override=args.title_theme, character=char_display)
    display = primary.get("display_name", primary.get("name", "music"))

    # The intro blurb is inferred from the FINISHED mix's vibe — its actual songs (their
    # lyric-derived titles) — not the profile's mood/theme lists (user, 2026-06-24). The song
    # titles already come from each track's own lyrics (name_tracks), so they carry the mix's feel.
    blurb = None
    if args.blurb_file:
        blurb = Path(args.blurb_file).read_text(encoding="utf-8").strip()
    if not blurb:
        blurb = f"I made this one for the late nights — {total} of {display.lower()}."

    tags = build_tags(primary, moods, themes, usecase=usecase)

    lines = [
        "# Title", "",
        title, "",
        "# Description", "",
        blurb, "",
        SUBSCRIBE_NOTE, "",
        SUPPORT_NOTE, "",
        "Tracklist:",
        *tracklist_lines, "",
        f"_Total: {total}_", "",
        " ".join(f"#{h}" for h in hashtags), "",
        "# Tags (paste into YouTube Studio's Tags box, comma-separated)", "",
        ", ".join(tags),
    ]

    md_path = out.with_suffix(".youtube.md")
    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote {md_path}")


if __name__ == "__main__":
    main()
