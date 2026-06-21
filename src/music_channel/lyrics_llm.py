"""Lyric/title/name/blurb generation via a local LLM served by LM Studio.

Talks to LM Studio's OpenAI-compatible server (http://localhost:1234) over
stdlib HTTP — no extra pip deps. We can't have ACE *hear* the melody to write
lyrics (that needs the v1.5 5Hz LM, which has no Windows build), so instead we
hand the LLM a guideline plus the instrumental's *measured* key and BPM, so the
words are shaped by real properties of the track. Different every run (sampled),
but reproducible when a seed is passed.

Default model is the bigger, better `qwopus3.6-35b-a3b-v1-mtp` (same model
profile_baker uses); `GEMMA` is kept as a lighter fallback. qwopus is a
REASONING model — it ALWAYS spends part of its token budget "thinking" before
the final answer, even for a single-word reply: measured 900-1200
`reasoning_tokens` for a one-line track title and for a short intro paragraph
alike, with enough run-to-run variance that even a 2500-token budget still
hit an empty completion once in testing. `chat_template_kwargs:
{"enable_thinking": false}` and a `/no_think` directive in the prompt were
both tried against this model and neither suppressed the reasoning. So every
call here budgets `max_tokens=4096` regardless of how short the expected
answer is; too small a budget gets `finish_reason: "length"` with a
fully-consumed reasoning budget and an EMPTY `content` (seen in
profile_baker's listen.py, and reproduced here for the name/lyrics/blurb
calls before this budget was raised). Generation itself is fast (~75 tok/s
measured), so the larger budget costs a few extra seconds, not minutes —
but an empty completion can still happen on a long enough reasoning tail, so
every generator function explicitly treats it as a failure (returns None)
rather than silently returning blank text, and callers fall back to a
deterministic default.

Returns None on any failure so the caller can fall back to pooled/fixed lyrics.
"""
import json
import shutil
import subprocess
import urllib.error
import urllib.request

BASE_URL = "http://localhost:1234/v1"
QWOPUS = "qwopus3.6-35b-a3b-v1-mtp"
GEMMA = "google/gemma-4-e4b"
DEFAULT_MODEL = QWOPUS
LMS_FALLBACK = r"C:\Users\elius\.lmstudio\bin\lms.exe"

SYSTEM = (
    "You are a lyricist for soulful, atmospheric liquid drum and bass tracks. "
    "These tracks are MOSTLY INSTRUMENTAL — the melody and instrumentation lead, "
    "and the voice (a breathy, close, girlfriend-like female singer) is only an "
    "occasional accent, never wall-to-wall. Write VERY SHORT, sparse, spacious "
    "lyrics built around ONE memorable, hummable hook line that repeats — the "
    "emotional core of the track. Favour concrete sensory imagery (the night, "
    "light, water, distance, holding on and letting go, breathing, time) over "
    "abstract statements; keep it emotive, intimate and a little vulnerable. Lines "
    "should be short, open and singable (vowel-heavy). Output ONLY the lyrics using "
    "the section tags [verse], [chorus], [inst] on their own lines, with long "
    "[inst] sections dominating and the chorus hook reused. Keep each sung line "
    "under 8 words. No title, no commentary, no explanation, no markdown."
)


def generate_lyrics(guideline: str, bpm: int | None = None, key: str | None = None,
                    seed: int | None = None, model: str = DEFAULT_MODEL,
                    base_url: str = BASE_URL, timeout: float = 180.0) -> str | None:
    """Ask the local LLM for tagged lyrics. Returns the text, or None on failure."""
    details = []
    if bpm:
        details.append(f"~{bpm} BPM")
    if key:
        details.append(f"in {key}")
    meta = (" (" + ", ".join(details) + ")") if details else ""

    user = (
        f"Write lyrics for a mostly-instrumental liquid DnB track{meta}. {guideline} "
        "The track is instrumental-led: open with an [inst] section, then ONE short "
        "2-line verse, an [inst] break, then a [chorus] of ONE short repeated hook "
        "line (the song's emotional centre), and end on an [inst] section. Vocals "
        "are sparse, soulful accents floating over an instrumental bed."
    )
    body = {
        "model": model,
        "temperature": 1.0,
        "max_tokens": 4096,
        "messages": [
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": user},
        ],
    }
    if seed is not None:
        body["seed"] = int(seed)

    req = urllib.request.Request(
        f"{base_url}/chat/completions",
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.load(resp)
        text = data["choices"][0]["message"]["content"].strip()
    except (urllib.error.URLError, KeyError, TimeoutError, json.JSONDecodeError) as e:
        print(f"[lyrics_llm] falling back (LLM unavailable): {e}")
        return None
    if not text:
        print("[lyrics_llm] falling back (empty completion — model ran out of budget thinking)")
        return None

    return _clean(text)


SONG_SYSTEM = (
    "You are a professional songwriter for soulful, emotive drum and bass. Write "
    "complete, singable lyrics for a FULL song. Use ONLY the section tags [verse] and "
    "[chorus], each on its own line, with FOUR lines of real lyrics under each tag. "
    "The [chorus] must be a strong, memorable, repeated hook — the emotional centre "
    "— and identical both times it appears. Draw on the genre's emotional world: "
    "love and longing, escape, the night and the city, water and light, holding on "
    "and letting go, hope and nostalgia. Favour concrete sensory imagery over "
    "abstract statements; keep it heartfelt and a little vulnerable. Never leave a "
    "section empty; never use [inst], [bridge] or [intro]. Structure exactly: "
    "[verse], [chorus], [verse], [chorus]. Each line 6-10 words, natural, singable "
    "and emotive. Output ONLY the lyrics — no title, no commentary, no markdown."
)


def generate_song_lyrics(guideline: str, bpm: int | None = None, key: str | None = None,
                         seed: int | None = None, model: str = DEFAULT_MODEL,
                         base_url: str = BASE_URL, timeout: float = 180.0) -> str | None:
    """Dense, fully-written lyrics for full-song engines (YuE).

    YuE's stage-1 misbehaves on sparse input (empty sections / 2-line verses cause
    silence or out-of-range tokens), so this asks for full 4-line sections and no
    [inst] breaks — unlike `generate_lyrics`, which is intentionally sparse for ACE.
    """
    details = []
    if bpm:
        details.append(f"~{bpm} BPM")
    if key:
        details.append(f"in {key}")
    meta = (" (" + ", ".join(details) + ")") if details else ""

    user = (
        f"Write full song lyrics{meta}. {guideline} Two verses and one repeating, "
        "memorable four-line chorus hook (identical each time), every section fully "
        "written out (four lines each)."
    )
    body = {
        "model": model,
        "temperature": 1.0,
        "max_tokens": 4096,
        "messages": [
            {"role": "system", "content": SONG_SYSTEM},
            {"role": "user", "content": user},
        ],
    }
    if seed is not None:
        body["seed"] = int(seed)

    req = urllib.request.Request(
        f"{base_url}/chat/completions",
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.load(resp)
        text = data["choices"][0]["message"]["content"].strip()
    except (urllib.error.URLError, KeyError, TimeoutError, json.JSONDecodeError) as e:
        print(f"[lyrics_llm] song-lyrics fallback (LLM unavailable): {e}")
        return None
    if not text:
        print("[lyrics_llm] song-lyrics fallback (empty completion — model ran out of budget thinking)")
        return None

    return _clean(text)


NAME_SYSTEM = (
    "You name instrumental liquid drum and bass tracks. Reply with ONE evocative "
    "track title only: all lowercase, no quotes, no surrounding punctuation, no "
    "explanation."
)


def generate_name(vibe: str, seed: int | None = None, length_hint: str = "2 to 4 words",
                  model: str = DEFAULT_MODEL, base_url: str = BASE_URL,
                  timeout: float = 120.0) -> str | None:
    """Ask the local LLM for a short track title from a vibe description.
    `length_hint` lets the caller vary title length (e.g. "1 to 2 words")."""
    body = {
        "model": model,
        "temperature": 1.0,
        "max_tokens": 4096,
        "messages": [
            {"role": "system", "content": NAME_SYSTEM},
            {"role": "user", "content": f"Name an instrumental liquid drum and bass track. Use {length_hint}, all lowercase. Vibe: {vibe}"},
        ],
    }
    if seed is not None:
        body["seed"] = int(seed)
    req = urllib.request.Request(
        f"{base_url}/chat/completions",
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.load(resp)
        text = data["choices"][0]["message"]["content"].strip()
    except (urllib.error.URLError, KeyError, TimeoutError, json.JSONDecodeError) as e:
        print(f"[lyrics_llm] name fallback (LLM unavailable): {e}")
        return None
    if not text:
        print("[lyrics_llm] name fallback (empty completion — model ran out of budget thinking)")
        return None
    return text


BLURB_SYSTEM = (
    "You write short, evocative intro paragraphs for the YouTube description of an "
    "AI-generated drum & bass mix video. Output ONLY the intro: 2-4 short sentences, "
    "atmospheric and sensory, set up a mood/scene. No title, no tracklist, no "
    "hashtags, no markdown, no quotes, at most one emoji."
)


def generate_description_blurb(display_name: str, moods: list[str], themes: list[str],
                               runtime: str, track_count: int, seed: int | None = None,
                               model: str = DEFAULT_MODEL, base_url: str = BASE_URL,
                               timeout: float = 180.0) -> str | None:
    """Ask the local LLM for a short YouTube-description intro paragraph."""
    mood_s = ", ".join(moods[:4]) or "atmospheric"
    theme_s = ", ".join(themes[:4]) or "late night"
    user = (
        f"Mix: {track_count} tracks, {runtime} of {display_name}. "
        f"Moods: {mood_s}. Themes: {theme_s}. Write the intro paragraph."
    )
    body = {
        "model": model,
        "temperature": 0.9,
        "max_tokens": 4096,
        "messages": [
            {"role": "system", "content": BLURB_SYSTEM},
            {"role": "user", "content": user},
        ],
    }
    if seed is not None:
        body["seed"] = int(seed)
    req = urllib.request.Request(
        f"{base_url}/chat/completions",
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.load(resp)
        text = data["choices"][0]["message"]["content"].strip()
    except (urllib.error.URLError, KeyError, TimeoutError, json.JSONDecodeError) as e:
        print(f"[lyrics_llm] blurb fallback (LLM unavailable): {e}")
        return None
    if not text:
        print("[lyrics_llm] blurb fallback (empty completion — model ran out of budget thinking)")
        return None
    return _clean(text).strip()


def _already_loaded(model: str, base_url: str = BASE_URL) -> bool:
    try:
        with urllib.request.urlopen(f"{base_url}/models", timeout=5) as resp:
            data = json.load(resp)
        return any(m.get("id") == model for m in data.get("data", []))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError):
        return False


def load_model(model: str = DEFAULT_MODEL) -> None:
    """Ensure LM Studio's server is up and the LLM is loaded (both idempotent).

    Checks /v1/models first and skips the `lms load` call if it's already
    resident — a reload otherwise costs ~15-20s of dead time for nothing."""
    if _already_loaded(model):
        print(f"[lyrics_llm] {model} already loaded, skipping reload")
        return
    lms = shutil.which("lms") or LMS_FALLBACK
    try:
        subprocess.run([lms, "server", "start"], capture_output=True, timeout=60,
                       text=True, encoding="utf-8", errors="replace")
        subprocess.run([lms, "load", model, "--gpu", "max", "-y"],
                       capture_output=True, timeout=300,
                       text=True, encoding="utf-8", errors="replace")
        print(f"[lyrics_llm] loaded {model}")
    except Exception as e:
        print(f"[lyrics_llm] load skipped: {e}")


def unload_model(model: str = DEFAULT_MODEL) -> None:
    """Free the LLM's VRAM once lyrics are written, before ACE loads its model."""
    lms = shutil.which("lms") or LMS_FALLBACK
    try:
        subprocess.run([lms, "unload", model], capture_output=True, timeout=30,
                       text=True, encoding="utf-8", errors="replace")
        print(f"[lyrics_llm] unloaded {model}")
    except Exception as e:  # never block generation on an unload hiccup
        print(f"[lyrics_llm] unload skipped: {e}")


def _clean(text: str) -> str:
    """Strip stray code fences / blank-line noise, keep tag structure intact."""
    lines = [ln.rstrip() for ln in text.splitlines() if not ln.strip().startswith("```")]
    # collapse 3+ blank lines to one
    out, blanks = [], 0
    for ln in lines:
        if ln.strip():
            blanks = 0
            out.append(ln)
        else:
            blanks += 1
            if blanks == 1:
                out.append("")
    return "\n".join(out).strip() + "\n"


if __name__ == "__main__":
    print(generate_lyrics(
        "Mood: warm, intimate, nocturnal, tender. Theme: being close to someone late at night.",
        bpm=174, key="F major", seed=42,
    ))
