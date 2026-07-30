#!/usr/bin/env python
"""Name the tracks in a hand-built tracklist/ folder, preserving the `NN ` order prefix.

The stock name_tracks.py only matches `[profile_seed].wav` / `profile_seed_master.wav`; a
hand-curated tracklist holds `NN <profile>_<seed>.wav` (bare, NN-prefixed). This names them in
ONE LLM pass (same lyrics_llm.generate_names + vibe/style helpers) and renames to the flow's
`NN <Title> [profile_seed].wav` form that cover_art/metadata/video parse. Re-runnable.
"""
import os
import sys

os.environ["PYTHONUTF8"] = "1"
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.stderr.reconfigure(encoding="utf-8", errors="replace")

import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]   # src/music_channel/ -> repo root
sys.path.insert(0, str(REPO / "src"))
from music_channel import lyrics_llm
from music_channel.name_tracks import sanitize, style_for, vibe_for

TL = REPO / "output/mira_vol1/tracklist"

items = []
for f in sorted(TL.glob("*.wav")):
    stem = f.stem
    m = re.match(r"^(\d+)\s+(.*)$", stem)        # optional NN prefix
    nn, rest = (m.group(1), m.group(2)) if m else ("", stem)
    mb = re.search(r"\[(.+)_(\d+)\]$", rest)     # already named: <title> [profile_seed]
    mr = re.match(r"^(.+)_(\d+)$", rest)         # bare: profile_seed
    if mb:
        profile, seed = mb.group(1), mb.group(2)
    elif mr:
        profile, seed = mr.group(1), mr.group(2)
    else:
        print(f"SKIP (unparseable): {f.name}")
        continue
    items.append((nn, profile, seed, f))

print(f"naming {len(items)} tracks in {TL}", flush=True)
lyrics_llm.load_model()
names = lyrics_llm.generate_names(
    [vibe_for(p) for _nn, p, _s, _f in items],
    length_hint="mostly one word, two at most",
    style=style_for(items[0][1]) if items else "liquid drum and bass",
)
lyrics_llm.unload_model()

rows = []
for (nn, profile, seed, f), raw in zip(items, names, strict=False):
    title = sanitize(raw or profile)
    prefix = f"{nn} " if nn else ""
    new = f.with_name(f"{prefix}{title} [{profile}_{seed}].wav")
    if new != f:
        f.rename(new)
    rows.append((nn, title, profile, seed))
    print(f"{nn:>3} {profile:28s} -> {title}", flush=True)

md = "# Mira Vol 1 tracklist\n\n| # | Title | Profile | Seed |\n|---|-------|---------|------|\n"
for nn, title, profile, seed in rows:
    md += f"| {nn} | {title} | {profile} | {seed} |\n"
(TL.parent / "track_names.md").write_text(md, encoding="utf-8")
print(f"\nwrote {TL.parent / 'track_names.md'} ({len(rows)} tracks)", flush=True)
