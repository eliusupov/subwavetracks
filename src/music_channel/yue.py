"""Engine: YuE (exllamav2) — full songs with SUNG vocals (local, GPU).

Runs under `D:\\ai-music\\.venv-yue`. Wraps the YuE-exllamav2 `infer.py` pipeline
(stage1 7B + stage2 1B, both exl2-quantized to fit 16 GB) and adapts it to the
shared `config/genres/*.yaml` profiles: a space-separated genre/mood/vocal tag
string (what YuE wants) is derived from the profile, and lyrics are written per
run by the local LLM (`lyrics_llm`) unless `vocal.lyrics` is set.

YuE reloads its big models per song, so this is the slowest engine (minutes per
track). Each profile is one infer.py run; the final merged track is transcoded to
our `<profile>_<seed>.wav` convention.

Usage:
  D:/ai-music/.venv-yue/Scripts/python.exe src/music_channel/yue.py \
      liquid_dnb [more...] [--seed N] [--out-dir output/<session>]
Prints `Wrote <path>` per track (same contract as music.py / ace15.py).
"""
import argparse
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from music_channel import cache_env  # noqa: F401  pins HF/torch caches to NVMe (import before model libs)
from music_channel import lyrics_llm, session
from music_channel.profiles import load_genre, pick_bpm, vocal_guideline

YUE_ROOT = Path(r"D:\ai-music\YuE-exllamav2")
YUE_PY = r"D:\ai-music\.venv-yue\Scripts\python.exe"
YUE_SCRIPTS = r"D:\ai-music\.venv-yue\Scripts"
S1_MODEL = r"D:\ai-music\yue-models\s1-7B-6.0bpw"
S2_MODEL = r"D:\ai-music\yue-models\s2-1B-8.0bpw"

RUN_N_SEGMENTS = 2          # lyric sections to generate (song length). Keep small:
                            # the stage1 model + KV cache must fit in 16 GB VRAM, else
                            # the Windows driver spills to system RAM and crawls.
AUDIO_EXTS = (".mp3", ".wav", ".flac")
# YuE needs DENSE lyrics — sparse/empty sections make stage-1 emit silence or
# out-of-range tokens. Fallback mirrors that shape (4 lines/section, no [inst]).
FALLBACK_LYRICS = (
    "[verse]\nLate night city glow is calling out my name\n"
    "Neon on the water, nothing stays the same\n"
    "I have been waiting here for the morning light\n"
    "Let the rhythm carry me on through the night\n\n"
    "[chorus]\nHold on, don't let go, we are almost home\n"
    "Floating on the radio, never alone\n"
    "Every heartbeat echoes in the dark\n"
    "Find me where the rivers start\n\n"
    "[verse]\nDrifting soft and slow across the open sky\n"
    "Chasing every memory as it passes by\n"
    "Somewhere in the silence I can hear you sing\n"
    "Carry me to morning on a quiet wing\n\n"
    "[chorus]\nHold on, don't let go, we are almost home\n"
    "Floating on the radio, never alone\n"
    "Every heartbeat echoes in the dark\n"
    "Find me where the rivers start\n"
)


def drop_empty_segments(lyrics: str) -> str:
    """Remove bracketed sections with no content (e.g. empty [inst]) — they crash
    YuE's stage-1. Mirrors YuE's own `\\[(\\w+)\\](.*?)` splitter."""
    segs = re.findall(r"\[(\w+)\](.*?)(?=\[|\Z)", lyrics, re.DOTALL)
    kept = [f"[{tag}]\n{body.strip()}\n" for tag, body in segs if body.strip()]
    return "\n".join(kept).strip() + "\n" if kept else lyrics


def genre_tags(genre: dict, rng: random.Random) -> str:
    """YuE wants loose space-separated tags (style, mood, vocal gender/timbre).

    Keep it parser-safe: no '&' or punctuation (those break YuE's prompt), and
    spell the style out. YuE's tag vocabulary has NO "drum and bass" / "liquid"
    label, so the spelled-out style is mostly free text the model only weakly
    follows. The real DnB lever is tempo/energy: we anchor on the IN-VOCAB tags
    `fast-paced`, `electronic`, `808 bass` and `danceable`, which actually push
    YuE toward fast breakbeats — plus the spelled-out style for flavour.
    """
    voice = (genre.get("vocal") or {}).get("voice", "female vocal")
    gender = "male" if "male" in voice and "female" not in voice else "female"
    style = genre.get("display_name", genre["name"]).lower().replace("&", "and")
    style = re.sub(r"[^a-z0-9 ]", " ", style)
    mood = rng.choice(genre.get("moods") or ["emotional"]).lower()
    # Concise + gender FIRST: a long tag list buried the gender and YuE sang a
    # high male voice. Lead with "smooth <gender> vocal", then the DnB anchors.
    tags = f"smooth {gender} vocal {style} fast-paced electronic 808 bass {mood}"
    return " ".join(tags.split())


def _ffmpeg() -> str:
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    win = r"C:\Users\elius\AppData\Local\Microsoft\WinGet\Links\ffmpeg.exe"
    if os.path.exists(win):
        return win
    raise FileNotFoundError("ffmpeg not found")


def generate_one(genre: dict, lyrics: str, out_dir: Path, seed: int) -> Path:
    rng = random.Random(seed)
    tags = genre_tags(genre, rng)
    print(f"[yue][seed {seed}] :: {tags}")

    tmp = Path(tempfile.mkdtemp(prefix=f"yue_{genre['name']}_", dir=str(out_dir)))
    genre_txt = tmp / "genre.txt"
    lyrics_txt = tmp / "lyrics.txt"
    genre_txt.write_text(tags + "\n", encoding="utf-8")
    lyrics_txt.write_text(lyrics, encoding="utf-8")
    run_out = tmp / "run"

    # infer.py chains stage1->stage2->postprocess by calling `python ...`, so the
    # venv's Scripts dir must be first on PATH for `python` to be the venv python.
    env = dict(os.environ)
    env["PATH"] = YUE_SCRIPTS + os.pathsep + env.get("PATH", "")

    cmd = [
        YUE_PY, "src/yue/infer.py",
        "--stage1_use_exl2", "--stage2_use_exl2",
        "--stage1_model", S1_MODEL, "--stage2_model", S2_MODEL,
        # Q4 KV cache + modest cache sizes so stage1 (6.0bpw 7B) fits in 16 GB
        # VRAM without the driver spilling to system RAM (which crawls).
        "--stage1_cache_mode", "Q4", "--stage1_cache_size", "8192",
        "--stage2_cache_mode", "Q4", "--stage2_cache_size", "8192",
        "--genre_txt", str(genre_txt), "--lyrics_txt", str(lyrics_txt),
        "--run_n_segments", str(RUN_N_SEGMENTS),
        "--output_dir", str(run_out), "--seed", str(seed),
    ]
    proc = subprocess.run(cmd, cwd=str(YUE_ROOT), env=env,
                          capture_output=True, text=True, encoding="utf-8", errors="replace")
    if proc.returncode != 0:
        raise RuntimeError(f"infer.py failed (rc={proc.returncode}): {proc.stderr[-400:].strip()}")

    # The final merged track is the audio file in run_out root (intermediates are
    # in recons/ vocoder/ stage1/ stage2/ subdirs).
    finals = [p for p in run_out.glob("*") if p.suffix.lower() in AUDIO_EXTS and p.is_file()]
    if not finals:
        raise RuntimeError(f"no final audio in {run_out}; tail: {proc.stdout[-300:]}")
    final = max(finals, key=lambda p: p.stat().st_mtime)

    dst = out_dir / f"{genre['name']}_{seed}.wav"
    subprocess.run([_ffmpeg(), "-y", "-i", str(final), "-ar", "44100",
                    "-c:a", "pcm_s16le", str(dst)], check=True, capture_output=True)
    shutil.rmtree(tmp, ignore_errors=True)
    return dst


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("profiles", nargs="+")
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--out-dir", default=None)
    args = ap.parse_args()

    # Absolute: infer.py runs with cwd=YUE_ROOT, so relative paths would break.
    out_dir = (Path(args.out_dir) if args.out_dir else session.new_session_dir()).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    genres = {p: load_genre(p) for p in args.profiles}
    seeds = {p: (args.seed if args.seed is not None else random.randint(0, 2**31 - 1))
             for p in args.profiles}

    # Write all lyrics first (LLM loaded then unloaded) to free VRAM for YuE.
    lyrics_llm.load_model()
    lyrics = {}
    for p, genre in genres.items():
        fixed = (genre.get("vocal") or {}).get("lyrics")
        if fixed:
            lyrics[p] = fixed
        else:
            rng = random.Random(seeds[p])
            text = lyrics_llm.generate_song_lyrics(
                vocal_guideline(genre, rng), bpm=pick_bpm(genre, rng), seed=seeds[p],
            ) or FALLBACK_LYRICS
            lyrics[p] = drop_empty_segments(text)   # YuE chokes on empty sections
    lyrics_llm.unload_model()

    for p in args.profiles:
        try:
            out = generate_one(genres[p], lyrics[p], out_dir, seeds[p])
            print(f"Wrote {out}")
        except Exception as e:
            print(f"FAILED {p}: {e}")


if __name__ == "__main__":
    main()
