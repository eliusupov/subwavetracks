"""Lyric/title/name/blurb generation via a local LLM served by LM Studio.

Talks to LM Studio's OpenAI-compatible server (http://localhost:1234) over
stdlib HTTP — no extra pip deps. We can't have ACE *hear* the melody to write
lyrics (that needs the v1.5 5Hz LM, which has no Windows build), so instead we
hand the LLM a guideline plus the instrumental's *measured* key and BPM, so the
words are shaped by real properties of the track. Different every run (sampled),
but reproducible when a seed is passed.

Default model is `qwen3.6-35b-a3b-uncensored-hauhaucs-aggressive` (kept under
the `QWOPUS` name below since it fills the same "main/heavy" role profile_baker also
uses); `GEMMA` is kept as a lighter fallback. This model is a REASONING model — it
ALWAYS spends part of its token budget "thinking" before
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
import re
import shutil
import subprocess
import urllib.error
import urllib.request

BASE_URL = "http://localhost:1234/v1"
QWOPUS = "qwen3.6-35b-a3b-uncensored-hauhaucs-aggressive"
QWOPUS_FALLBACK = "qwopus3.6-35b-a3b-v1-mtp"  # the original qwopus model, demoted to a fallback
GEMMA = "google/gemma-4-e4b"
DEFAULT_MODEL = QWOPUS
LMS_FALLBACK = r"C:\Users\elius\.lmstudio\bin\lms.exe"

# The channel is single-genre by default (liquid DnB) but the genre-initiator adds others
# (vaporwave, …). Genre-specific text is parameterized: `style` = the genre name and
# `lyric_style` = the genre's lyric CHARACTER (delivery + subject world). Both default to the
# DnB values so existing behavior is unchanged. Per-genre overrides come from the profile's
# `display_name` + `vocal.lyric_style`/`vocal.voice` (see profiles + the genre-initiator playbook).
# The DnB default folds in the hook-centric / sensory-imagery guidance from PR #1.
DEFAULT_STYLE = "liquid drum and bass"
DEFAULT_LYRIC_STYLE = (
    "These tracks are MOSTLY INSTRUMENTAL — the melody and instrumentation lead, and the "
    "voice (a breathy, close, girlfriend-like female singer) is only an occasional accent, "
    "never wall-to-wall. Write VERY SHORT, sparse, spacious lyrics built around ONE "
    "memorable, hummable hook line that repeats — the emotional core of the track. Favour "
    "concrete sensory imagery (the night, light, water, distance, holding on and letting go, "
    "breathing, time) over abstract statements; keep it intimate, emotive and a little "
    "vulnerable, with short, open, singable (vowel-heavy) lines."
)


def _lyrics_system(style: str, lyric_style: str, voice: str | None) -> str:
    v = f" The voice is {voice}." if voice else ""
    return (
        f"You are a lyricist for {style} tracks. {lyric_style}{v} "
        "Output ONLY the lyrics using the section tags [verse], [chorus], [inst] on their "
        "own lines, with long [inst] sections dominating. Keep each sung line under 8 words. "
        "No title, no commentary, no explanation, no markdown."
    )


def generate_lyrics(guideline: str, bpm: int | None = None, key: str | None = None,
                    seed: int | None = None, style: str = DEFAULT_STYLE,
                    lyric_style: str | None = None, voice: str | None = None,
                    model: str = DEFAULT_MODEL,
                    base_url: str = BASE_URL, timeout: float = 180.0) -> str | None:
    """Ask the local LLM for tagged lyrics. Returns the text, or None on failure.

    `style` = genre name, `lyric_style` = genre lyric character (delivery + subject world),
    `voice` = the profile's voice descriptor — all genre-parameterized (defaults = DnB)."""
    details = []
    if bpm:
        details.append(f"~{bpm} BPM")
    if key:
        details.append(f"in {key}")
    meta = (" (" + ", ".join(details) + ")") if details else ""

    # Male/female-oriented perspective from the voice descriptor ("female" before "male"
    # since "female" contains "male"). Instrumental/no-voice tracks get no perspective line.
    g = (voice or "").lower()
    persp = (" Write the lyrics from a woman's first-person perspective." if "female" in g
             else " Write the lyrics from a man's first-person perspective." if "male" in g
             else "")
    user = (
        f"Write lyrics for a mostly-instrumental {style} track{meta}. {guideline}{persp} "
        "The track is instrumental-led but carries a fuller vocal arc: open with an "
        "[inst] section, then a short 2-line [verse], an [inst] break, a second short "
        "2-line [verse], a short 2-line [chorus], an [inst] break, a short 2-line "
        "[bridge], then repeat the [chorus], and end on an [inst] section. Keep the "
        "sung lines short and sparse over the instrumental bed."
    )
    system = _lyrics_system(style, lyric_style or DEFAULT_LYRIC_STYLE, voice)
    body = {
        "model": model,
        "temperature": 1.0,
        "max_tokens": 4096,
        "messages": [
            {"role": "system", "content": system},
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


def _name_system(style: str) -> str:
    return (
        f"You name instrumental {style} tracks. Reply with ONE evocative track title only: "
        "all lowercase, no quotes, no surrounding punctuation, no explanation."
    )


def generate_name(vibe: str, seed: int | None = None, length_hint: str = "1 to 2 words",
                  style: str = DEFAULT_STYLE, model: str = DEFAULT_MODEL,
                  base_url: str = BASE_URL, timeout: float = 120.0) -> str | None:
    """Ask the local LLM for a short track title from a vibe description.
    `length_hint` lets the caller vary title length (e.g. "1 to 2 words")."""
    body = {
        "model": model,
        "temperature": 1.0,
        "max_tokens": 4096,
        "messages": [
            {"role": "system", "content": _name_system(style)},
            {"role": "user", "content": f"Name an instrumental {style} track. Use {length_hint}, all lowercase. Vibe: {vibe}"},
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


def _names_system(style: str) -> str:
    return (
        f"You name instrumental {style} tracks. You receive a numbered list of track vibes "
        "and reply with a numbered list of titles, one per line, formatted EXACTLY as "
        "`N. title` matching the input numbers. Each title is evocative, 1 to 2 words, all "
        "lowercase, no quotes, no punctuation. Every title must be DISTINCT from the others. "
        "Output ONLY the numbered list of titles — no preamble, no commentary."
    )


def generate_names(vibes: list[str], length_hint: str = "1 to 2 words",
                   seed: int | None = None, style: str = DEFAULT_STYLE,
                   model: str = DEFAULT_MODEL,
                   base_url: str = BASE_URL, timeout: float = 300.0) -> list[str | None]:
    """Name MANY tracks in ONE LLM call — naming is cheap, so a single pass beats one
    request per track (user, 2026-06-20). Returns a list aligned to `vibes`; any entry the
    model didn't return (or a total parse failure) comes back None so the caller can fall
    back to a default. The `[profile_seed]` filename suffix keeps files unique even if two
    titles happen to collide, so duplicate titles are at worst cosmetic, never data loss."""
    if not vibes:
        return []
    listing = "\n".join(f"{i + 1}. {v}" for i, v in enumerate(vibes))
    user = (f"Name these {len(vibes)} instrumental {style} tracks. Each title "
            f"{length_hint}, all lowercase, every title distinct. Reply as `N. title`, one "
            f"per line, matching these numbers:\n\n{listing}")
    body = {
        "model": model,
        "temperature": 1.0,
        "max_tokens": 8192,
        "messages": [
            {"role": "system", "content": _names_system(style)},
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
        print(f"[lyrics_llm] batch-name fallback (LLM unavailable): {e}")
        return [None] * len(vibes)

    # Parse `N. title` lines, taking the LAST line per number (a thinking model may restate
    # the numbered vibes before giving final titles). Reject over-long matches so a leaked
    # vibe line can't masquerade as a title.
    parsed: dict[int, str] = {}
    for ln in text.splitlines():
        m = re.match(r"\s*(\d+)\s*[.):]\s*(.+?)\s*$", ln)
        if not m:
            continue
        num, title = int(m.group(1)), m.group(2).strip()
        if 1 <= num <= len(vibes) and len(title.split()) <= 5 and len(title) <= 40:
            parsed[num] = title
    out = [parsed.get(i + 1) for i in range(len(vibes))]
    if not any(out):
        print("[lyrics_llm] batch-name fallback (no titles parsed)")
    return out


def _blurb_system(style: str) -> str:
    return (
        f"You write the YouTube description intro for Mira, the DJ and cover girl of "
        f"the SUB WAVE TRACKS channel, who has just delivered a {style} mix to her audience. "
        "Mira's voice is calm, warm and grounded — soft-spoken, quietly confident, mellow and "
        "a little introspective. She sounds like a close friend sharing something she loves, "
        "never dramatic, flashy or mysterious. "
        "Output ONLY the intro: exactly ONE short sentence, atmospheric and sensory, "
        "written in Mira's first-person voice as if she's speaking directly to the listener. "
        "No title, no tracklist, no hashtags, no markdown, no quotes, at most one emoji."
    )


def generate_description_blurb(display_name: str, moods: list[str], themes: list[str],
                               runtime: str, track_count: int, seed: int | None = None,
                               style: str | None = None,
                               model: str = DEFAULT_MODEL, base_url: str = BASE_URL,
                               timeout: float = 180.0) -> str | None:
    """Ask the local LLM for a short YouTube-description intro paragraph.
    `style` (the genre) defaults to `display_name` so the blurb isn't genre-locked."""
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
            {"role": "system", "content": _blurb_system(style or display_name or DEFAULT_STYLE)},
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
