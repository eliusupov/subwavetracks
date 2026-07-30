# Channel brand identity

Locked 2026-06-17. Don't re-derive.

## Name / handle

- Display brand: **`SUB WAVE TRACKS`** — three separate words, all-caps.
- Handle: `@subwavetracks`. Gmail: `subwavetracks@gmail.com`.
- Baked into `cover_art.py`'s `BRAND_NAME` and `branding.py`'s `--brand` default.
- Never revert to `SUBWAVETRACKS` (one word) or the old placeholder `LIQUID DNB` anywhere brand text renders. The user explicitly corrected the squashed form — only handle/email squash.

## Assets — `src/music_channel/branding.py`

One-time channel-identity assets, reusing `cover_art.py`'s palette/fonts.

- `--kind avatar` → 1024×1024 monogram (default text `SWT`).
- `--kind banner` → 2560×1440, text inside YouTube's 1546×423 cross-device-safe centered zone.
- `--style house` (cream/ink/red/cyan badge, matches the retro box-art frame) vs `--style sunset` (purple→orange synthwave gradient + horizon grid + chrome text).
- Chosen: **house avatar + sunset banner** (house stays legible at ~26px; sunset is richer on the banner canvas). Canonical copies: `assets/branding/avatar.png`, `assets/branding/banner.png`.
- Re-run `branding.py` after any palette/font change in `cover_art.py`.

Channel "About" text: `assets/branding/channel_description.txt` — one-time, channel-level. Distinct from `metadata.py`'s per-video text.

## Ko-fi

- URL: `https://ko-fi.com/subwavetracks` (replaced an initial Buy Me a Coffee plan).
- Description: `assets/branding/kofi_description.txt` (mission framing — "best and most pleasant AI music out there"). Profile pic = `assets/branding/kofi_avatar.png` (copy of the chosen avatar).
- Also linked at the bottom of `assets/branding/channel_description.txt`.

## Fixed description lines (every video)

`metadata.py` unconditionally inserts these right after the intro blurb, as **two separate paragraphs** — not LLM-generated, not per-run configurable:

```
Subscribe if you enjoyed the vibe!

Support the channel: https://ko-fi.com/subwavetracks
```

(`SUBSCRIBE_NOTE` / `SUPPORT_NOTE`. The user rejected a single combined line — they must stay split.) The blurb itself is 1–2 sentences, not 2–4 — the description was too long.

Full mechanics: the `youtube-metadata` skill. Cover-frame template that consumes the brand text: `docs/ENGINE_NOTES.md` + `cover/`.
