"""Tests for src/music_channel/profiles.py.

All tests are pure Python / YAML — no GPU, no model loading.
"""
import random

import pytest

import music_channel.profiles as profiles

# ---------------------------------------------------------------------------
# load_genre
# ---------------------------------------------------------------------------

class TestLoadGenre:
    def test_loads_base_profile(self, genre_dir):
        g = profiles.load_genre("test_base")
        assert g["name"] == "test_base"
        assert g["music_prompt"] == "a chill test beat"

    def test_fork_inherits_base_fields(self, genre_dir):
        g = profiles.load_genre("test_fork")
        # BPM from base
        assert g["bpm_range"] == [100, 120]
        # key_pool inherited
        assert "in C major" in g["key_pool"]

    def test_fork_appends_prompt_add(self, genre_dir):
        g = profiles.load_genre("test_fork")
        assert g["music_prompt"] == "a chill test beat, with extra sparkle"

    def test_fork_overrides_specific_keys(self, genre_dir):
        g = profiles.load_genre("test_fork")
        # vocal block overridden by the fork
        assert g["vocal"]["voice"] == "breathy tenor"

    def test_fork_strips_base_key_from_result(self, genre_dir):
        g = profiles.load_genre("test_fork")
        assert "base" not in g

    def test_resolves_baked_fallback(self, baked_dir, monkeypatch):
        # baked_test.yaml lives in BAKED_DIR, not GENRE_DIR
        g = profiles.load_genre("baked_test")
        assert g["name"] == "baked_test"
        assert g["music_prompt"] == "baked genre prompt"

    def test_missing_genre_raises(self, genre_dir):
        with pytest.raises(FileNotFoundError):
            profiles.load_genre("nonexistent_genre")

    def test_simple_genre_no_base(self, genre_dir):
        g = profiles.load_genre("test_simple")
        assert g["music_prompt"] == "simple genre no extras"
        assert "base" not in g


# ---------------------------------------------------------------------------
# build_prompt
# ---------------------------------------------------------------------------

class TestBuildPrompt:
    def test_includes_music_prompt(self, genre_dir):
        g = profiles.load_genre("test_base")
        rng = random.Random(42)
        prompt = profiles.build_prompt(g, rng)
        assert "a chill test beat" in prompt

    def test_includes_bpm_in_range(self, genre_dir):
        g = profiles.load_genre("test_base")
        for seed in range(20):
            rng = random.Random(seed)
            prompt = profiles.build_prompt(g, rng)
            # extract the bpm number
            import re
            m = re.search(r"(\d+) bpm", prompt)
            assert m, f"No BPM in prompt: {prompt}"
            bpm = int(m.group(1))
            assert 100 <= bpm <= 120

    def test_samples_pool_entries(self, genre_dir):
        g = profiles.load_genre("test_base")
        rng = random.Random(7)
        prompt = profiles.build_prompt(g, rng)
        all_pool_vals = (
            g["key_pool"] + g["lead_pool"] + g["bass_pool"] + g["mood_pool"]
        )
        assert any(v in prompt for v in all_pool_vals)

    def test_samples_prompt_variations(self, genre_dir):
        g = profiles.load_genre("test_base")
        all_variations = g["prompt_variations"]
        # Over many seeds at least one variation should appear
        found = False
        for seed in range(30):
            prompt = profiles.build_prompt(g, random.Random(seed))
            if any(v in prompt for v in all_variations):
                found = True
                break
        assert found

    def test_no_effects_when_disabled(self, genre_dir, monkeypatch):
        monkeypatch.delenv("EFFECTS", raising=False)
        monkeypatch.delenv("NO_EFFECTS", raising=False)
        monkeypatch.setattr(profiles, "ENABLE_EFFECTS", False)
        g = profiles.load_genre("test_base")
        rng = random.Random(0)
        prompt = profiles.build_prompt(g, rng)
        for eff in g["effects_pool"]:
            assert eff not in prompt

    def test_genre_without_bpm_omits_bpm_part(self, genre_dir):
        g = profiles.load_genre("test_simple")
        rng = random.Random(0)
        prompt = profiles.build_prompt(g, rng)
        assert "bpm" not in prompt


# ---------------------------------------------------------------------------
# pick_effects
# ---------------------------------------------------------------------------

class TestPickEffects:
    def test_returns_empty_by_default(self, genre_dir, monkeypatch):
        monkeypatch.setattr(profiles, "ENABLE_EFFECTS", False)
        monkeypatch.delenv("EFFECTS", raising=False)
        monkeypatch.delenv("NO_EFFECTS", raising=False)
        g = profiles.load_genre("test_base")
        result = profiles.pick_effects(g, random.Random(0))
        assert result == []

    def test_enabled_via_env(self, genre_dir, monkeypatch):
        monkeypatch.setattr(profiles, "ENABLE_EFFECTS", False)
        monkeypatch.setenv("EFFECTS", "1")
        monkeypatch.delenv("NO_EFFECTS", raising=False)
        g = profiles.load_genre("test_base")
        result = profiles.pick_effects(g, random.Random(0))
        assert len(result) >= 1

    def test_no_effects_env_overrides_enable(self, genre_dir, monkeypatch):
        monkeypatch.setattr(profiles, "ENABLE_EFFECTS", True)
        monkeypatch.setenv("NO_EFFECTS", "1")
        g = profiles.load_genre("test_base")
        result = profiles.pick_effects(g, random.Random(0))
        assert result == []

    def test_returns_subset_of_pool(self, genre_dir, monkeypatch):
        monkeypatch.setattr(profiles, "ENABLE_EFFECTS", True)
        monkeypatch.delenv("NO_EFFECTS", raising=False)
        g = profiles.load_genre("test_base")
        pool = g["effects_pool"]
        result = profiles.pick_effects(g, random.Random(1))
        assert all(e in pool for e in result)

    def test_genre_without_effects_pool(self, genre_dir, monkeypatch):
        monkeypatch.setattr(profiles, "ENABLE_EFFECTS", True)
        monkeypatch.delenv("NO_EFFECTS", raising=False)
        g = profiles.load_genre("test_simple")
        result = profiles.pick_effects(g, random.Random(0))
        assert result == []


# ---------------------------------------------------------------------------
# build_caption
# ---------------------------------------------------------------------------

class TestBuildCaption:
    def test_instrumental_caption_no_vocals(self, genre_dir, monkeypatch):
        monkeypatch.setattr(profiles, "INSTRUMENTAL_ONLY", True)
        monkeypatch.delenv("ALLOW_VOCALS", raising=False)
        g = profiles.load_genre("test_base")
        caption = profiles.build_caption(g, random.Random(0))
        # user 2026-07-01: "instrumental, no vocals" text dropped (fought the DiT, trash music);
        # instrumental/=param + [Instrumental] lyrics token carry it instead.
        assert "instrumental, no vocals" not in caption
        assert "warm female vocal" not in caption

    def test_vocal_caption_with_allow_vocals(self, genre_dir, monkeypatch):
        monkeypatch.setattr(profiles, "INSTRUMENTAL_ONLY", True)
        monkeypatch.setenv("ALLOW_VOCALS", "1")
        # Use a profile whose vocal.instrumental is False
        g = profiles.load_genre("test_vocal")
        caption = profiles.build_caption(g, random.Random(0))
        assert "soaring soprano" in caption

    def test_single_prompt_caption_uses_music_prompt(self, genre_dir, monkeypatch):
        # No `ace_style` -> the profile's music_prompt IS the caption (one-prompt wiring).
        monkeypatch.setattr(profiles, "INSTRUMENTAL_ONLY", True)
        monkeypatch.delenv("ALLOW_VOCALS", raising=False)
        g = profiles.load_genre("test_base")
        caption = profiles.build_caption(g, random.Random(0))
        assert "a chill test beat" in caption

    def test_legacy_caption_uses_display_name_and_ace_style(self, genre_dir, monkeypatch):
        # `ace_style` set -> legacy short caption = display_name + ace_style (+ switch).
        monkeypatch.setattr(profiles, "INSTRUMENTAL_ONLY", True)
        monkeypatch.delenv("ALLOW_VOCALS", raising=False)
        g = profiles.load_genre("test_legacy")
        caption = profiles.build_caption(g, random.Random(0))
        assert "test legacy" in caption.lower()
        assert "soulful and atmospheric" in caption
        # user 2026-07-01: "instrumental, no vocals" text dropped (fought the DiT, trash music).
        assert "instrumental, no vocals" not in caption

    def test_legacy_vocal_caption_appends_voice(self, genre_dir, monkeypatch):
        # Legacy path appends the profile `voice` for vocal takes (single-prompt does not).
        monkeypatch.setattr(profiles, "INSTRUMENTAL_ONLY", True)
        monkeypatch.setenv("ALLOW_VOCALS", "1")
        g = profiles.load_genre("test_legacy")
        caption = profiles.build_caption(g, random.Random(0))
        assert "warm alto" in caption

    def test_caption_excludes_bpm(self, genre_dir, monkeypatch):
        # Tempo is passed as the `bpm` generation PARAM (generate_one), NOT baked into the caption
        # text — ACE's tutorial: "fix metadata in parameters, not in Caption text". Baking it in
        # also conflicted with the param (separate pick_bpm draws).
        monkeypatch.setattr(profiles, "INSTRUMENTAL_ONLY", True)
        monkeypatch.delenv("ALLOW_VOCALS", raising=False)
        g = profiles.load_genre("test_base")
        caption = profiles.build_caption(g, random.Random(0))
        assert "bpm" not in caption.lower()


# ---------------------------------------------------------------------------
# is_instrumental
# ---------------------------------------------------------------------------

class TestIsInstrumental:
    def test_true_when_instrumental_only(self, monkeypatch):
        monkeypatch.setattr(profiles, "INSTRUMENTAL_ONLY", True)
        monkeypatch.delenv("ALLOW_VOCALS", raising=False)
        assert profiles.is_instrumental({}) is True

    def test_escape_hatch_allow_vocals(self, monkeypatch):
        monkeypatch.setattr(profiles, "INSTRUMENTAL_ONLY", True)
        monkeypatch.setenv("ALLOW_VOCALS", "1")
        # Profile with instrumental=False in vocal block
        genre = {"vocal": {"instrumental": False}}
        assert profiles.is_instrumental(genre) is False

    def test_vocal_instrumental_flag_respected(self, monkeypatch):
        monkeypatch.setattr(profiles, "INSTRUMENTAL_ONLY", False)
        monkeypatch.delenv("ALLOW_VOCALS", raising=False)
        genre = {"vocal": {"instrumental": True}}
        assert profiles.is_instrumental(genre) is True

    def test_no_vocal_block_defaults_false(self, monkeypatch):
        monkeypatch.setattr(profiles, "INSTRUMENTAL_ONLY", False)
        monkeypatch.delenv("ALLOW_VOCALS", raising=False)
        assert profiles.is_instrumental({}) is False


# ---------------------------------------------------------------------------
# pick_bpm / pick_duration / lora_for / vocal_keyscale / vocal_guideline
# ---------------------------------------------------------------------------

class TestPickBpm:
    def test_returns_value_in_range(self, genre_dir):
        g = profiles.load_genre("test_base")
        for seed in range(20):
            bpm = profiles.pick_bpm(g, random.Random(seed))
            assert 100 <= bpm <= 120

    def test_returns_none_when_no_bpm_range(self, genre_dir):
        g = profiles.load_genre("test_simple")
        assert profiles.pick_bpm(g, random.Random(0)) is None


class TestPickDuration:
    def test_instrumental_uses_length_range(self, genre_dir):
        g = profiles.load_genre("test_base")
        for seed in range(20):
            dur = profiles.pick_duration(g, random.Random(seed), instrumental=True)
            assert 120 <= dur <= 180

    def test_vocal_uses_vocal_length_range(self, genre_dir):
        g = profiles.load_genre("test_base")
        for seed in range(20):
            dur = profiles.pick_duration(g, random.Random(seed), instrumental=False)
            assert 90 <= dur <= 120

    def test_fallback_when_no_vocal_range(self, genre_dir):
        # test_simple has no length_range_sec or vocal_length_range_sec
        g = profiles.load_genre("test_simple")
        # Should fall back to target_length_sec default (180)
        dur = profiles.pick_duration(g, random.Random(0), instrumental=False)
        assert dur == 180


class TestLoraFor:
    def test_returns_path_and_scale(self, genre_dir):
        g = profiles.load_genre("test_base")
        path, scale = profiles.lora_for(g)
        assert path == "D:/lora/test/final"
        assert scale == 0.35

    def test_returns_none_none_when_missing(self, genre_dir):
        g = profiles.load_genre("test_simple")
        path, scale = profiles.lora_for(g)
        assert path is None
        assert scale is None


class TestVocalKeyscale:
    def test_returns_keyscale_from_profile(self, genre_dir):
        g = profiles.load_genre("test_fork")
        assert profiles.vocal_keyscale(g) == "F minor"

    def test_returns_default_when_missing(self, genre_dir):
        g = profiles.load_genre("test_base")
        assert profiles.vocal_keyscale(g) == profiles.DEFAULT_KEYSCALE


class TestDurationFor:
    """duration_for: instrumental = uniformly random length (no long-bias); vocal =
    estimated by counting the agent's lyrics. Both clamped to the genre's kind range."""
    INST = {"length_range_sec": [100, 200]}
    VOC = {"length_range_sec": [100, 200], "vocal_length_range_sec": [120, 240]}
    LONG_LYRIC = ("[Intro]\n[Verse]\n" + "\n".join(f"l{i}" for i in range(12))
                  + "\n[Chorus]\nbig hook\n[Outro]\n")

    def test_instrumental_random_uniform_within_range(self):
        rng = random.Random(0)
        vals = [profiles.duration_for(self.INST, "[Instrumental]", True, rng) for _ in range(3000)]
        assert all(100 <= v <= 200 for v in vals)          # never escapes the range
        assert min(vals) < 130 and max(vals) > 195         # spans the whole range
        assert 140 < sum(vals) / len(vals) < 160           # uniform → mean near the midpoint (150)

    def test_vocal_counts_lyrics_more_lines_longer(self):
        rng = random.Random(0)
        short = profiles.duration_for(self.VOC, "[Intro]\n[Chorus]\nhook\n[Outro]\n", False, rng)
        long = profiles.duration_for(self.VOC, self.LONG_LYRIC, False, rng)
        assert 120 <= short <= long <= 240                 # count-based, monotonic, bounded

    def test_vocal_clamps_to_range(self):
        rng = random.Random(0)
        huge = "[Verse]\n" + "\n".join(f"line {i}" for i in range(100))
        assert profiles.duration_for(self.VOC, huge, False, rng) == 240          # clamp hi
        assert profiles.duration_for(self.VOC, "[Intro]\n[Outro]\n", False, rng) == 120  # clamp lo

    def test_vocal_falls_back_to_length_range(self):
        g = {"length_range_sec": [100, 200]}               # no vocal_length_range_sec
        d = profiles.duration_for(g, self.LONG_LYRIC, False, random.Random(0))
        assert 100 <= d <= 200

    def test_no_range_is_model_inferred(self):
        assert profiles.duration_for({}, "[Verse]\nx\n", False, random.Random(0)) == -1.0
        assert profiles.duration_for({}, "[Instrumental]", True, random.Random(0)) == -1.0

    def test_real_pendulum_yaml_bounded(self):
        g = profiles.load_genre("liquid_dnb_male_pendulum")
        rng = random.Random(0)
        lo, hi = g["length_range_sec"]
        assert all(lo <= profiles.duration_for(g, "[Instrumental]", True, rng) <= hi
                   for _ in range(200))
        vlo, vhi = g["vocal_length_range_sec"]
        d = profiles.duration_for(g, self.LONG_LYRIC, False, rng)
        assert vlo <= d <= vhi


class TestInstrumentalStructure:
    """instrumental_structure: canonical techno arc. No `structure:` or dur<0 → bare token; short/normal
    → one breakdown + two drops; a long track (> long_track_sec) → one extra breakdown+drop (cap 2);
    no [Rebuild]/[Main]/[Intro] (dropped the cold DJ intro); every song opens [Build], ends [Outro]."""
    ST = {"structure": {"long_track_sec": 360}}
    TAGS = {"[Build]", "[Drop]", "[Breakdown]", "[Outro]"}

    def test_no_structure_block_is_bare_token(self):
        assert profiles.instrumental_structure({}, 300, 130, random.Random(0)) == "[Instrumental]"

    def test_unknown_duration_is_bare_token(self):
        assert profiles.instrumental_structure(self.ST, -1.0, 130, random.Random(0)) == "[Instrumental]"

    def test_valid_tags_and_bookends(self):
        s = profiles.instrumental_structure(self.ST, 300, 130, random.Random(0))
        lines = s.splitlines()
        assert lines[0] == "[Build]" and lines[-1] == "[Outro]"   # no cold intro; opens on the build
        assert set(lines) <= self.TAGS
        assert lines.count("[Breakdown]") == 1               # short/normal track = exactly one breakdown
        assert lines.count("[Drop]") == 2                    # two drops around it
        assert "[Rebuild]" not in lines and "[Main]" not in lines and "[Intro]" not in lines

    def test_long_track_adds_one_breakdown_capped(self):
        s = profiles.instrumental_structure(self.ST, 450, 130, random.Random(0))  # > long_track_sec
        lines = s.splitlines()
        assert lines.count("[Breakdown]") == 2               # long DJ track = a second breakdown, capped
        assert lines.count("[Drop]") == 3
        assert len(profiles.instrumental_structure(self.ST, 450, 130, random.Random(0)).splitlines()) \
            > len(profiles.instrumental_structure(self.ST, 300, 130, random.Random(0)).splitlines())

    # DnB overrides `sections` to open on a MUSICAL [Intro] (research 2026-07-01) — same two-drops /
    # one-breakdown arc as techno, just with the melodic-signpost intro techno drops.
    DNB = {"structure": {"sections": ["[Intro]", "[Build]", "[Drop]", "[Breakdown]", "[Build]", "[Drop]"],
                         "long_track_sec": 360}}

    def test_dnb_arc_opens_on_intro(self):
        lines = profiles.instrumental_structure(self.DNB, 240, 174, random.Random(0)).splitlines()
        assert lines[0] == "[Intro]" and lines[-1] == "[Outro]"
        assert lines.count("[Breakdown]") == 1 and lines.count("[Drop]") == 2

    def test_dnb_long_track_extra_breakdown_capped(self):
        lines = profiles.instrumental_structure(self.DNB, 400, 174, random.Random(0)).splitlines()
        assert lines[0] == "[Intro]" and lines.count("[Breakdown]") == 2 and lines.count("[Drop]") == 3

    # City pop = pop SONG FORM (verse/chorus/bridge), no EDM build/drop/breakdown.
    CITYPOP = {"structure": {"sections": ["[Intro]", "[Verse]", "[Chorus]", "[Verse]", "[Chorus]",
                                          "[Bridge]", "[Chorus]"], "long_track_sec": 600}}
    # Mallsoft = minimal loop drift: intro → verse → verse → outro, no chorus/drop.
    MALLSOFT = {"structure": {"sections": ["[Intro]", "[Verse]", "[Verse]"], "long_track_sec": 900}}

    def test_citypop_is_song_form(self):
        lines = profiles.instrumental_structure(self.CITYPOP, 210, 120, random.Random(0)).splitlines()
        assert lines[0] == "[Intro]" and lines[-1] == "[Outro]"
        assert lines.count("[Chorus]") == 3 and "[Bridge]" in lines
        assert not ({"[Drop]", "[Breakdown]", "[Build]"} & set(lines))   # never EDM tags

    def test_mallsoft_is_minimal_loop(self):
        # long track must NOT sprout EDM sections (long_track_sec high) — just intro/verse/verse/outro.
        lines = profiles.instrumental_structure(self.MALLSOFT, 390, 66, random.Random(0)).splitlines()
        assert lines == ["[Intro]", "[Verse]", "[Verse]", "[Outro]"]
