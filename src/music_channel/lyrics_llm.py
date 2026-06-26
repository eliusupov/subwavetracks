"""Lyric/title/name/blurb generation via a local LLM served by LM Studio.

Talks to LM Studio's OpenAI-compatible server (http://localhost:1234) over
stdlib HTTP — no extra pip deps. We can't have ACE *hear* the melody to write
lyrics (that needs the v1.5 5Hz LM, which has no Windows build), so instead we
hand the LLM a guideline plus the instrumental's *measured* key and BPM, so the
words are shaped by real properties of the track. Different every run (sampled),
but reproducible when a seed is passed.

Default model is `qwen3.6-35b-a3b-uncensored-hauhaucs-aggressive` (the `QWOPUS` name —
the "main" role profile_baker also uses); `GEMMA` (gemma-4-e4b) is kept as a fallback.
The 35B MoE is bigger/better at coherent, on-format lyrics; it's ~19.6 GB so LM Studio
partial-offloads to CPU during the LLM-only lyric phase (slower, but unloaded before ACE).
Every call budgets a generous `max_tokens` (see MAX_TOKENS) so a reasoning/thinking tail
can't consume the whole window and leave content empty.

Returns None on any failure so the caller can fall back to pooled/fixed lyrics.
"""
import json
import re
import shutil
import subprocess
import urllib.error
import urllib.request

BASE_URL = "http://localhost:1234/v1"
QWOPUS = "qwen3.6-35b-a3b-uncensored-hauhaucs-aggressive"  # default everywhere (user 2026-06-22)
QWOPUS_FALLBACK = "google/gemma-4-e4b"  # fallback when the default is unavailable
GEMMA = "google/gemma-4-e4b"
# mythos-nano is a REASONING model: it spends ~1400+ hidden reasoning_tokens before the
# answer even for a one-line reply, and the complex lyric prompt pushes that higher. Budget
# generously so the reasoning tail can't consume the whole window and leave content EMPTY
# (which silently drops us to FALLBACK_LYRICS — every vocal track then sings the same words).
# Doubled to 16384 (user 2026-06-22): the single-call BOTH-arcs request emits more output, and
# we have context headroom — the model's context easily fits prompt + both versions + reasoning.
MAX_TOKENS = 16384
DEFAULT_MODEL = QWOPUS
LMS_FALLBACK = r"C:\Users\elius\.lmstudio\bin\lms.exe"
# The channel's current DJ / cover girl -- whose voice narrates the YouTube description.
# Her name + voice are read from characters/<name>.md (single source of truth); see _blurb_system.
DJ_CHARACTER = "mira"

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
    "memorable, hummable hook line that repeats — the emotional core of the track. Centre the "
    "words on LOVE — longing, desire, closeness, missing someone, falling and holding on. "
    "STAY COHERENT, this matters most: keep ONE first-person voice singing to ONE 'you', "
    "capture ONE moment or feeling for the whole song, and make every line follow naturally "
    "from the line before and build toward the hook — a single connected thought, NOT a list "
    "of unrelated images. Each verse should make plain sense on its own and the chorus must "
    "pay off what the verses set up. Use natural, complete, grammatical phrasing that actually "
    "sings (no word-salad fragments); ground it in a little fresh, concrete sensory detail — "
    "a LOOSE, vague suggestion (a small physical moment between two people), never a checklist, "
    "and AVOID overused aesthetic clichés — in particular NO neon lights / neon city imagery; "
    "keep it intimate, romantic, emotive and a little vulnerable, in short, open, vowel-heavy lines."
)


# Two vocal arcs. The LONG arc (verse / verse / chorus / chorus) only fits tracks 2:30+; on
# shorter tracks the words get crammed, so those use the SHORT arc (one verse + one repeated-hook
# chorus -- one fewer verse + one fewer chorus-repeat). We generate BOTH at lyric time and pick
# per track by its chosen length at generation (see ace15.write_lyrics + generate_one).
LYRIC_STRUCTURE_LONG = (
    "The track is instrumental-led but carries a slightly fuller vocal arc: open with an "
    "[Intro] instrumental section, then a short 2-line [Verse], an [Instrumental] break, a "
    "second short 2-line [Verse], a short 2-line [Chorus], an [Instrumental] break, then repeat "
    "the [Chorus], and end on an [Outro] section. Keep the sung lines short and sparse over the "
    "instrumental bed."
)
LYRIC_STRUCTURE_SHORT = (
    "The track is instrumental-led: open with an [Intro] instrumental section, then ONE short "
    "2-line [Verse], an [Instrumental] break, then a [Chorus] of ONE short repeated hook "
    "line (the song's emotional centre), and end on an [Outro] section. Vocals "
    "are sparse, soulful accents floating over an instrumental bed."
)
# Tracks at/above this length (seconds) use the long arc; shorter use the short arc. 154s = 2:34
# = 112 bars @174 BPM, the natural crossover: the biggest clean 16-bar SHORT arc and the smallest
# clean 16-bar LONG arc both land here (below = 2-sung-section arc; above = room for 2nd verse +
# chorus). BPM varies 170-180 so this is sized to the canonical 174.
LONG_STRUCTURE_MIN_SEC = 154


def _lyrics_system(style: str, lyric_style: str, voice: str | None) -> str:
    v = f" The voice is {voice}." if voice else ""
    return (
        f"You are a world-class lyricist for {style} — soulful, atmospheric, mostly instrumental "
        f"music where the voice is a sparse, emotive accent over an instrumental bed, not "
        f"wall-to-wall.{v} {lyric_style} "
        "Write about ONE real, relatable human experience people recognize (missing someone; "
        "reaching for your phone then remembering they're gone; pretending you're over them). MAKE "
        "PLAIN SENSE — write like you talk, natural word order, no contortion for poetry or rhyme; "
        "every line must be paraphrasable (if it sounds nice but means nothing, cut it). One "
        "first-person voice to ONE 'you' in ONE moment, each line following the last. SHOW don't "
        "tell in verses but for a CLEAR meaning (concrete action + specific detail, not vague "
        "imagery); the hook states the true thing plainly. Meaning before imagery — no stacked "
        "metaphors, no decorative filler. Sparse, singable, vowel-heavy short lines; one hook line "
        "(the [Chorus]). NEVER use neon / neon-city imagery, rave tropes, or cliche love pairs "
        "(fire/desire, heart/apart). "
        "Output ONLY the lyrics using ONLY these exact section tags on their own lines — [Intro], "
        "[Verse], [Chorus], [Instrumental], [Outro] (capitalized exactly so) — with long "
        "[Instrumental] sections dominating. Keep each sung line under 8 words. No title, no "
        "commentary, no explanation, no markdown."
    )


def generate_lyrics(guideline: str, bpm: int | None = None, key: str | None = None,
                    seed: int | None = None, style: str = DEFAULT_STYLE,
                    lyric_style: str | None = None, voice: str | None = None,
                    structure: str = "long",
                    model: str = DEFAULT_MODEL,
                    base_url: str = BASE_URL, timeout: float = 180.0) -> str | None:
    """Ask the local LLM for tagged lyrics. Returns the text, or None on failure.

    `style` = genre name, `lyric_style` = genre lyric character (delivery + subject world),
    `voice` = the profile's voice descriptor — all genre-parameterized (defaults = DnB).
    `structure` = "long" (full arc, 2:40+) or "short" (one verse + repeated hook, 4 fewer bars)."""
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
    arc = LYRIC_STRUCTURE_SHORT if structure == "short" else LYRIC_STRUCTURE_LONG
    user = (
        f"Write lyrics for a mostly-instrumental {style} track{meta}. {guideline}{persp} {arc}"
    )
    system = _lyrics_system(style, lyric_style or DEFAULT_LYRIC_STYLE, voice)
    body = {
        "model": model,
        "temperature": 1.0,
        "max_tokens": MAX_TOKENS,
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


def _variants_system(style: str, lyric_style: str, voice: str | None) -> str:
    # Distilled from lyrics/GUIDELINE_PROMPT.md (craft rules) + the genre's lyric_style (its world).
    # When a craft/genre rule changes there, re-distill these lines. The OUTPUT CONTRACT below must
    # stay identical (the response parser keys on the === markers).
    v = f" The voice is {voice}." if voice else ""
    return (
        f"You are a world-class lyricist for {style} — soulful, atmospheric, mostly instrumental "
        f"music where the voice is a sparse, emotive accent floating over an instrumental bed, NOT "
        f"wall-to-wall.{v} {lyric_style} "
        "WRITE LIKE THIS (priority order — get the first three right before any craft): "
        "(1) ABOUT A REAL, RELATABLE HUMAN EXPERIENCE — ONE real thing people actually go through "
        "and recognize (missing someone; reaching for your phone then remembering they're gone; "
        "loving someone more than they love you; pretending you're over them). If it points at no "
        "real experience it's worthless decoration; be specific and a little vulnerable, the exact "
        "small detail is what makes a stranger feel seen. "
        "(2) MAKE PLAIN SENSE — WRITE LIKE YOU TALK: natural word order, normal grammar, "
        "contractions; do NOT contort or invert lines to sound poetic or to land a rhyme. Every "
        "line must pass the paraphrase test — if you can't say plainly what it MEANS, it's "
        "word-salad, don't write it. Say ONE clear thing; the listener must know immediately who's "
        "talking, to whom, about what. "
        "(3) ONE coherent thought: one first-person voice, one 'you', one moment, each line "
        "following from the one before; read top to bottom it must make sense as something a real "
        "person would actually say. "
        "(4) SHOW DON'T TELL in the verses but always for a CLEAR meaning — dramatize the real "
        "moment through one concrete action + specific detail, never vague pretty imagery (the hook "
        "MAY and should state the true thing plainly). "
        "(5) MEANING BEFORE IMAGERY: one plain image per line in service of the point; NO stacked "
        "or mixed metaphors, NO decorative lines that sound nice but mean nothing — plain can be "
        "beautiful. "
        "(6) SPARSE and SINGABLE: very short lines, few syllables, open vowel-heavy words, lots of "
        "space; ONE hook line (the [chorus]) that is the truest plainest statement of the "
        "experience, short and vowel-forward, the line a listener hums and goes 'that's me'. "
        "Rhyme only when it serves the meaning — a fresh near-rhyme or no rhyme beats a forced "
        "perfect rhyme; NEVER bend a line into nonsense or unnatural phrasing to rhyme. "
        "NEVER USE (generic AI/EDM filler): neon / neon lights / neon city; rave tropes ('hands "
        "up', 'feel the bass', 'the drop', 'we are one', 'all night long', 'lose control', "
        "'dancefloor'); cliche love pairs (fire/desire, heart/apart, 'broken heart', 'dancing in "
        "the rain', 'forever and always'); strings of abstract nouns standing in for a real feeling. "
        "Write TWO versions of the SAME song — a LONG and a SHORT version, both built on the "
        "SAME hook and theme so they're interchangeable. Also propose FOUR candidate TITLES for "
        "the song, each INFERRED FROM the lyrics — capturing the theme, mood and feeling the "
        "words express, NOT necessarily a phrase that literally appears in them — so the title "
        "evokes what the song is about. Order them best first; the channel keeps a registry of "
        "names already used on past tracks and takes the first of your candidates that's still "
        "free, so make the four DISTINCT from one another. "
        "Each is evocative and short. PREFER a SINGLE word; use TWO words when one doesn't quite "
        "capture it; go up to four words only when they form a natural phrase (e.g. "
        "'walking to the moon'). Put normal spaces between words; "
        "NEVER glue two words into one (e.g. 'holding on', not 'holdingon'). All lowercase, no "
        "quotes, no punctuation, ONE candidate per line. Use ONLY these exact section tags on their "
        "own lines — [Intro], [Verse], [Chorus], [Instrumental], [Outro] (capitalized exactly so) — "
        "with long [Instrumental] sections dominating, and keep each sung line under 8 "
        "words. Output EXACTLY this and nothing else:\n"
        "=== TITLES ===\n<candidate>\n<candidate>\n<candidate>\n<candidate>\n"
        "=== LONG ===\n<long version>\n=== SHORT ===\n<short version>"
    )


# Split a combined reply into its titles/long/short parts (the marker's own trailing `=` is eaten
# by the `=+`, so capture starts after it). Case-insensitive, DOTALL so tags span lines.
_VARIANT_RE_TITLES = re.compile(r"=+\s*TITLES?\s*=+(.*?)(?==+\s*LONG\s*=+|\Z)", re.DOTALL | re.IGNORECASE)
_VARIANT_RE_LONG = re.compile(r"=+\s*LONG\s*=+(.*?)(?==+\s*SHORT\s*=+|\Z)", re.DOTALL | re.IGNORECASE)
_VARIANT_RE_SHORT = re.compile(r"=+\s*SHORT\s*=+(.*)\Z", re.DOTALL | re.IGNORECASE)


def generate_lyrics_variants(bpm: int | None = None, key: str | None = None,
                             seed: int | None = None, style: str = DEFAULT_STYLE,
                             lyric_style: str | None = None, voice: str | None = None,
                             model: str = DEFAULT_MODEL,
                             base_url: str = BASE_URL, timeout: float = 180.0) -> dict:
    """Write BOTH the long and short vocal arc — plus a few lyrics-derived title candidates — in
    ONE LLM call (the context window easily fits all of it) and split the reply. One call is
    cheaper than separate ones and guarantees both arcs share the same hook/theme and the titles
    are inferred from that theme. We ask for SEVERAL titles because the name registry rejects names
    already used on past tracks, so a single suggestion would often collide; name_tracks takes the
    first candidate that's still free. Returns {"long": str|None, "short": str|None,
    "titles": list[str]}; an arc is None if the call failed or its marker was missing (caller
    falls back per-field), and `titles` is [] if none were parsed.

    The old random "Mood: X. Theme: Y." driver is gone (see lyrics/ + TRACK_TO_BRIEF.md). The
    craft + the genre's emotional world live in the system prompt (`_variants_system` + lyric_style);
    here the per-track brief is the target tempo (phrasing) + the arc structure. `key` is unused
    while vocals render free-key, but kept for the deferred audio-derived (instrumental→re-render)
    path, where the chosen track's measured key/brightness/energy fill a fuller brief."""
    g = (voice or "").lower()
    persp = (" Write from a woman's first-person perspective." if "female" in g
             else " Write from a man's first-person perspective." if "male" in g
             else "")
    tempo = (f" This track is ~{bpm} BPM — phrase the vocal SPARSE and half-time, long held vowels "
             f"with space for the beat (the drums are fast; the voice moves slow)." if bpm else "")
    user = (
        f"Write the lyrics for this {style} track.{persp}{tempo} "
        "Choose ONE concrete controlling image and stay inside it. Write BOTH versions on the same "
        "hook and theme. "
        f"LONG version structure: {LYRIC_STRUCTURE_LONG} "
        f"SHORT version structure: {LYRIC_STRUCTURE_SHORT} "
        "List four distinct title candidates inferred from the lyrics' theme and mood (best "
        "first, one per line) after '=== TITLES ===', the long version after '=== LONG ===', and "
        "the short version after '=== SHORT ==='."
    )
    body = {
        "model": model,
        "temperature": 1.0,
        "max_tokens": MAX_TOKENS,
        "messages": [
            {"role": "system", "content": _variants_system(style, lyric_style or DEFAULT_LYRIC_STYLE, voice)},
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
        print(f"[lyrics_llm] variants fallback (LLM unavailable): {e}")
        return {"long": None, "short": None, "titles": []}
    if not text:
        print("[lyrics_llm] variants fallback (empty completion — model ran out of budget thinking)")
        return {"long": None, "short": None, "titles": []}

    mt = _VARIANT_RE_TITLES.search(text)
    ml = _VARIANT_RE_LONG.search(text)
    ms = _VARIANT_RE_SHORT.search(text)
    long_ = _clean(ml.group(1)) if ml else None
    short_ = _clean(ms.group(1)) if ms else None
    # One candidate per line; drop blanks and any stray bullet/number prefixing. name_tracks
    # sanitizes + dedups these against the registry, so keep them raw-ish here.
    titles: list[str] = []
    if mt:
        for ln in mt.group(1).splitlines():
            # Strip only an explicit list marker ("1. ", "2) ", "- ", "* "), never a leading
            # digit that's part of the title itself (e.g. "2am").
            t = re.sub(r"^\s*(?:[-*•]\s+|\d+[.)]\s+)", "", ln).strip()
            if t:
                titles.append(t)
    if not long_ and not short_:
        # Model ignored the === format — don't discard usable lyrics; treat the whole reply as
        # the long arc, short falls back downstream.
        print("[lyrics_llm] variants: no === markers found, using whole reply as long")
        long_ = _clean(text)
    return {"long": long_, "short": short_, "titles": titles}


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
        "max_tokens": MAX_TOKENS,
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
        "`N. title` matching the input numbers. Each title is evocative and very short — "
        "PREFER a SINGLE word; use two words only when one genuinely can't capture it, so "
        "MOST titles are one word. All lowercase, no quotes, no punctuation. Every title "
        "must be DISTINCT from the others. "
        "Output ONLY the numbered list of titles — no preamble, no commentary."
    )


def generate_names(vibes: list[str], length_hint: str = "mostly one word (two only if needed)",
                   seed: int | None = None, style: str = DEFAULT_STYLE,
                   model: str = DEFAULT_MODEL,
                   base_url: str = BASE_URL, timeout: float = 300.0,
                   exclude: set[str] = frozenset()) -> list[str | None]:
    """Name MANY tracks in ONE LLM call — naming is cheap, so a single pass beats one
    request per track (user, 2026-06-20). Returns a list aligned to `vibes`; any entry the
    model didn't return (or a total parse failure) comes back None so the caller can fall
    back to a default. The `[profile_seed]` filename suffix keeps files unique even if two
    titles happen to collide, so duplicate titles are at worst cosmetic, never data loss."""
    if not vibes:
        return []
    listing = "\n".join(f"{i + 1}. {v}" for i, v in enumerate(vibes))
    exclude_line = ""
    if exclude:
        exclude_line = f"\n\nDo NOT reuse any of these names already used in previous volumes: {', '.join(sorted(exclude))}"
    user = (f"Name these {len(vibes)} instrumental {style} tracks. Each title "
            f"{length_hint}, all lowercase, every title distinct. Reply as `N. title`, one "
            f"per line, matching these numbers:\n\n{listing}{exclude_line}")
    body = {
        "model": model,
        "temperature": 1.0,
        "max_tokens": MAX_TOKENS,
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
    # The DJ's name + voice are pulled from her character sheet (characters/<name>.md), the
    # single source of truth for personality -- not hardcoded here. Edit the sheet and the
    # description voice updates. See src/music_channel/characters.py.
    from music_channel import characters
    name = characters.display_name(DJ_CHARACTER)
    voice = characters.dj_voice(DJ_CHARACTER)
    return (
        f"You write the YouTube description intro for {name}, the DJ and cover girl of "
        f"the SUB WAVE TRACKS channel, who has just dropped a {style} mix. "
        f"{name}'s voice is {voice}. "
        f"Output ONLY the intro: two or three short sentences in {name}'s first-person voice — keep it TIGHT, lean shorter, no filler. "
        f"The first sentence is a quiet self-introduction — understated, not performative — and it may fold in the release in the same breath. "
        f"She doesn't announce herself; she just says her name calmly, like 'It's {name}' or 'It's {name} — Vol. 1 is finally out'. "
        f"No 'Hey!' energy, no exclamation, no enthusiasm — she simply shows up. "
        f"Then, IN CHARACTER and in ONE short clause, she says WHY she chose to share THIS particular mix — a personal reason "
        f"that fits {name}'s personality (NOT a generic 'I made this for you'), tied to who she is. "
        f"Keep it brief; don't over-explain or pin it to the volume number. "
        "Then a closing line, honest and simple — warm, direct, a little introspective, like a close friend sharing something she loves. "
        "NOT poetic or overwrought — no metaphors about bodies, feelings settling, space between notes, or anything that reads like a lyric. "
        "No title, no tracklist, no hashtags, no markdown, no quotes. "
        f"Place exactly one emoji that fits {name}'s personality as described — it can vary between volumes; infer what suits her from her voice. "
        "The emoji goes at the END of the WHY-she-shared beat (the middle sentence), NOT at the very end. "
        "The closing line comes AFTER the emoji and ends with a plain period — do NOT end the blurb on the emoji."
    )


def generate_description_blurb(display_name: str, track_titles: list[str],
                               runtime: str, track_count: int, seed: int | None = None,
                               style: str | None = None,
                               model: str = DEFAULT_MODEL, base_url: str = BASE_URL,
                               timeout: float = 180.0) -> str | None:
    """Ask the local LLM for a short YouTube-description intro paragraph, inferred from the
    FINISHED mix's vibe — i.e. the actual songs in it (their lyric-derived titles) — instead of a
    profile's static mood/theme lists. `style` (the genre) defaults to `display_name` so the blurb
    isn't genre-locked."""
    titles_s = ", ".join(t for t in track_titles[:14] if t) or "untitled tracks"
    user = (
        f"Mix: {track_count} tracks, {runtime} of {display_name}. "
        f"The songs in it are: {titles_s}. Infer the overall mood and vibe of the mix from these "
        f"song titles, and write the intro paragraph reflecting that feel."
    )
    body = {
        "model": model,
        "temperature": 0.9,
        "max_tokens": MAX_TOKENS,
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
        # Match on the BASE id, ignoring any `@quant` suffix LM Studio appends (e.g. a
        # GUI-loaded `…aggressive@iq4_xs` must register as our `…aggressive` so we DON'T
        # reload it and clobber the GUI's load settings). The API resolves the base id fine.
        want = model.split("@")[0]
        return any(m.get("id", "").split("@")[0] == want for m in data.get("data", []))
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
        r = subprocess.run([lms, "load", model, "--gpu", "max", "-y"],
                           capture_output=True, timeout=300,
                           text=True, encoding="utf-8", errors="replace")
        # VERIFY the load actually took. `lms load` can fail (or the model fail to register)
        # while we'd otherwise blindly print "loaded" — then every call 400s straight into
        # FALLBACK lyrics. Confirm via /v1/models and surface the failure loudly.
        if _already_loaded(model):
            print(f"[lyrics_llm] loaded {model}")
        else:
            print(f"[lyrics_llm] WARNING: {model} did NOT load (rc={r.returncode}); "
                  f"stderr: {(r.stderr or '').strip()[:300]}")
    except Exception as e:
        print(f"[lyrics_llm] load skipped: {e}")


def unload_model(model: str = DEFAULT_MODEL) -> None:
    """Free the LLM's VRAM once lyrics are written, before ACE loads its model.

    Uses `lms unload --all` and VERIFIES. A model loaded with a quant suffix (e.g.
    `…aggressive@iq4_xs` — how the GUI "Remember settings" load registers it) does NOT match
    `lms unload <base-name>`, so the old targeted unload was a SILENT NO-OP: QWOPUS stayed
    resident (~4 GB VRAM + 19 GB with CPU offload) straight through the ACE render, risking OOM
    on a big run (user 2026-06-24). `--all` unloads regardless of identifier; then confirm via
    /v1/models so a failed unload is surfaced loudly, not assumed. See validate-llm-unload memory."""
    lms = shutil.which("lms") or LMS_FALLBACK
    try:
        subprocess.run([lms, "unload", "--all"], capture_output=True, timeout=30,
                       text=True, encoding="utf-8", errors="replace")
        if _already_loaded(model):
            print(f"[lyrics_llm] WARNING: {model} STILL resident after `lms unload --all` — ACE may OOM")
        else:
            print("[lyrics_llm] unloaded all models (VRAM freed for ACE)")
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
