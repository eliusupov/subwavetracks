"""detect_genre.py -- best-effort genre detection for the mastering flow (CLAP zero-shot, .venv-baker).

When the user doesn't say the genre, the mastering agent/skill calls this to pick the RIGHT reference
envelope. The grader + baseline are genre-specific, so the wrong reference masters to the wrong target
(a techno track graded vs DnB chases huge sub + a dark top it shouldn't have). CLAP embeds the audio
and a set of genre descriptions into one space; the closest description is the detected genre. We then
resolve it to an available <slug>_ref_stats.json -- else fall back to dnb_ref_stats.json and SAY SO.

USAGE
  BPY=D:/ai-music/.venv-baker/Scripts/python.exe
  $BPY detect_genre.py "track.wav" [--json]
"""
import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))          # src/music_channel/ — clap_util lives there
import clap_util  # noqa: E402  (inline cache_env guard lives atop clap_util)

# genre label -> (CLAP descriptor, reference slug). slug resolves to <slug>_ref_stats.json when we have one.
GENRES = {
    "drum and bass":     ("fast breakbeat drum and bass, heavy rolling sub bass and amen drums, 174 bpm", "dnb"),
    "liquid dnb":        ("smooth melodic liquid drum and bass, lush pads, soulful, rolling, 174 bpm", "dnb"),
    "techno":            ("driving hypnotic four-on-the-floor techno, deep, dark, club, 125-135 bpm", "techno"),
    "progressive house": ("melodic emotional progressive house, deep, four-on-the-floor, 122-126 bpm", "techno"),
    "house":             ("groovy four-on-the-floor house music, steady kick, soulful, 120-128 bpm", "house"),
    "trance":            ("uplifting trance, supersaw leads, big breakdown, driving kick, 138 bpm", "trance"),
    "city pop":          ("bright 80s japanese city pop, lush chords, funky bass, polished, melodic vocals, 90-115 bpm", "citypop"),
    "vaporwave":         ("slow chopped and screwed vaporwave, nostalgic, lo-fi, hazy, 70-90 bpm", "vaporwave"),
    "lofi hip hop":      ("mellow lo-fi hip hop beats, dusty, jazzy, relaxed, vinyl crackle, 70-90 bpm", "lofi"),
    "ambient":           ("beatless ambient soundscape, atmospheric pads, drone, no drums", "ambient"),
    "pop":               ("modern pop song with lead vocals, catchy, polished radio production", "pop"),
}


def resolve_ref(slug):
    """(stats, curve) filenames if a reference exists for this slug, else (None, None)."""
    stats, curve = f"{slug}_ref_stats.json", f"{slug}_ref_curve.npy"
    if (HERE / stats).exists():
        return stats, (curve if (HERE / curve).exists() else None)
    return None, None


def detect(track):
    labels = list(GENRES)
    desc_emb = clap_util.embed_text([GENRES[g][0] for g in labels])   # (G,512) L2-normed
    emb = clap_util.embed_file_pooled(track)                          # (512,)  L2-normed
    sims = emb @ desc_emb.T
    ranked = sorted(((labels[i], float(sims[i])) for i in range(len(labels))), key=lambda t: -t[1])
    top, top_score = ranked[0]
    slug = GENRES[top][1]
    stats, curve = resolve_ref(slug)
    fallback = stats is None
    if fallback:
        stats, curve = "dnb_ref_stats.json", "dnb_ref_curve.npy"
    return {"genre": top, "score": round(top_score, 4), "slug": slug,
            "stats": stats, "curve": curve, "fallback": fallback,
            "ranked": [(g, round(s, 4)) for g, s in ranked[:5]]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("track")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    r = detect(a.track)
    if a.json:
        print(json.dumps(r)); return
    print("CLAP genre detection (cosine to genre descriptors):")
    for g, s in r["ranked"]:
        print(f"  {g:<20} {s:+.3f}")
    print(f"\n-> detected: {r['genre']}  (slug {r['slug']}, confidence {r['score']:+.3f})")
    if r["fallback"]:
        print(f"!! no {r['slug']}_ref_stats.json -- FALLING BACK to dnb_ref_stats.json.")
        print(f"   For an accurate {r['slug']} master, build a reference first:")
        print(f"   build_reference.py \"FOLDER_OF_{r['slug'].upper()}_REFS\" --out {r['slug']}_ref_stats.json")
    print(f"   use:  --stats {r['stats']}" + (f"   --ref {r['curve']}" if r["curve"] else ""))


if __name__ == "__main__":
    main()
