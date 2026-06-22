"""Deep "listen" report for ONE reference slice -> refs/listen_<stem>.md.

Where analyze.py fingerprints the whole mix into terse aggregates, this dumps
EVERYTHING about a single track so you can tune profiles by ear-on-paper:
  - full librosa features (bpm/key/structure/dynamics/movement/onsets/repetition),
  - EVERY CLAP vocab tag ranked per category (not just the top-k analyze keeps),
  - a section-by-section pass (the track in thirds) so you can see how the lead /
    mood / texture evolve across intro -> middle -> outro,
  - optional LLM prose "listening notes" written from those measured facts,
  - a "profile knobs" block mapping the findings onto the YAML fields.

    PY=D:/ai-music/.venv-baker/Scripts/python.exe
    $PY profile_baker/listen.py --track flite_kairos [--llm qwopus|qwopus_fallback|gemma|none]
"""
import argparse
from pathlib import Path

import librosa
import numpy as np

import clap_util
import features as feat
import llm

HERE = Path(__file__).resolve().parent
REFS = HERE / "refs"
SECTIONS = ["intro", "middle", "outro"]


def _resolve(track: str) -> Path:
    """Find the slice whose filename contains `track`."""
    hits = [t for t in sorted((REFS / "tracks").glob("*.wav")) if track.lower() in t.name.lower()]
    if not hits:
        raise SystemExit(f"[inspect] no slice in refs/tracks matching {track!r}")
    return hits[0]


def _ranked_tags(emb: np.ndarray, vocab_emb: dict) -> dict:
    """All tags per category, sorted by cosine similarity (desc)."""
    out = {}
    for cat, (texts, embs) in vocab_emb.items():
        sims = embs @ emb
        order = np.argsort(sims)[::-1]
        out[cat] = [(texts[i], round(float(sims[i]), 3)) for i in order]
    return out


def _embed_window(y48: np.ndarray, start: int, win: int) -> np.ndarray:
    seg = y48[start:start + win]
    if len(seg) < win:
        seg = np.pad(seg, (0, win - len(seg)))
    m = clap_util.load_clap()
    emb = np.asarray(m.get_audio_embedding_from_data(x=seg[None, :].astype(np.float32),
                                                     use_tensor=False))
    return clap_util._norm(emb[0])


def inspect_track(track: str, llm_choice: str = "qwopus") -> Path:
    wav = _resolve(track)
    print(f"[inspect] {wav.name}")

    y, sr = feat.load(str(wav))
    f = feat.features(y, sr)

    vocab_emb = {cat: (texts, clap_util.embed_text(texts))
                 for cat, texts in clap_util.VOCAB.items()}
    whole = _ranked_tags(clap_util.embed_file_pooled(str(wav)), vocab_emb)

    # section-by-section: a 10s window from the centre of each third
    y48, _ = librosa.load(str(wav), sr=clap_util.CLAP_SR, mono=True)
    win = clap_util.WIN_SEC * clap_util.CLAP_SR
    thirds = np.linspace(0, max(1, len(y48) - win), len(SECTIONS)).astype(int)
    sections = {name: _ranked_tags(_embed_window(y48, s, win), vocab_emb)
                for name, s in zip(SECTIONS, thirds)}

    notes = _listening_notes(wav.stem[3:], f, whole, sections, llm_choice)
    out = REFS / f"listen_{wav.stem}.md"
    out.write_text(_render(wav, f, whole, sections, notes), encoding="utf-8")
    print(f"[inspect] {f['bpm']} bpm, {f['key']}; lead={whole['lead'][0][0]}; "
          f"vocals={whole['vocals'][0][0]}")
    print(f"[inspect] wrote {out}")
    return out


def _listening_notes(title: str, f: dict, whole: dict, sections: dict, llm_choice: str) -> str:
    if llm_choice == "none":
        return ""
    model = {"gptoss": llm.GPT_OSS, "qwopus": llm.QWOPUS,
              "qwopus_fallback": llm.QWOPUS_FALLBACK, "gemma": llm.GEMMA}[llm_choice]
    facts = (f"{f['bpm']} bpm, {f['key']} (key confidence {f['key_confidence']}), "
             f"{f['segments']} structural segments, dynamic range {f['dynamic_range_db']} dB, "
             f"spectral movement {f['spectral_movement']}, onset density {f['onset_density_hz']}/s, "
             f"repetition {f['repetition']}. "
             f"Leads: {[t for t, _ in whole['lead'][:3]]}. Moods: {[t for t, _ in whole['mood'][:3]]}. "
             f"Textures: {[t for t, _ in whole['texture'][:3]]}. Vocals: {whole['vocals'][0][0]}. "
             f"Across sections the dominant lead goes "
             f"{ ' -> '.join(sections[s]['lead'][0][0] for s in SECTIONS) }.")
    system = ("You are a music A&R describing a reference track from measured analysis, so a "
              "producer can recreate its vibe. Write 4-6 sentences of vivid, concrete listening "
              "notes: the feel, the arrangement arc, the sound palette, and what makes it NOT "
              "generic. No bullet points, no headings, no preamble.")
    llm.load(model)
    try:
        out = llm.chat(system, f"Track '{title}'. Analysis: {facts}", model=model,
                       temperature=0.6, max_tokens=500)
    finally:
        llm.unload(model)
    return (out or "").strip()


def _tag_line(pairs: list) -> str:
    return ", ".join(f"{t} ({s})" for t, s in pairs)


def _render(wav: Path, f: dict, whole: dict, sections: dict, notes: str) -> str:
    L = [f"# Listening report — {wav.stem[3:]}", "", f"`{wav.name}`", ""]
    if notes:
        L += ["## Listening notes", "", notes, ""]
    L += ["## Measured features", "",
          "| field | value |", "|-------|-------|",
          f"| bpm | {f['bpm']} |", f"| key | {f['key']} (conf {f['key_confidence']}) |",
          f"| duration | {f['duration_sec']}s |", f"| segments | {f['segments']} |",
          f"| dynamic range | {f['dynamic_range_db']} dB |",
          f"| spectral movement | {f['spectral_movement']} |",
          f"| onset density | {f['onset_density_hz']}/s |",
          f"| repetition | {f['repetition']} |", "",
          "## CLAP tags (whole track, all ranked)", ""]
    for cat in ("lead", "mood", "texture", "vocals"):
        L.append(f"- **{cat}**: {_tag_line(whole[cat])}")
    L += ["", "## Evolution (track in thirds)", "",
          "| section | top lead | top mood | top texture |",
          "|---------|----------|----------|-------------|"]
    for s in SECTIONS:
        L.append(f"| {s} | {sections[s]['lead'][0][0]} | {sections[s]['mood'][0][0]} "
                 f"| {sections[s]['texture'][0][0]} |")
    L += ["", "## Profile knobs (suggested)", "",
          f"- `bpm_range`: around {f['bpm']} (or its double if half-time was detected)",
          f"- `key_pool`: lead with **{f['key']}**",
          f"- `lead_pool`: {[t for t, _ in whole['lead'][:3]]}",
          f"- `mood_pool`: {[t for t, _ in whole['mood'][:3]]}",
          f"- `effects_pool` / textures: {[t for t, _ in whole['texture'][:3]]}",
          f"- vocals: **{whole['vocals'][0][0]}** "
          f"({'instrumental' if 'instrumental' in whole['vocals'][0][0] or 'no vocals' in whole['vocals'][0][0] else 'sung'})",
          ""]
    return "\n".join(L)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--track", required=True, help="substring of the slice filename, e.g. flite_kairos")
    ap.add_argument("--llm", choices=["gptoss", "qwopus", "qwopus_fallback", "gemma", "none"], default="gptoss")
    args = ap.parse_args()
    inspect_track(args.track, args.llm)
