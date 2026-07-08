"""Tests for build_caption's prompt_add_pool field (PHASE 2 T1, 2026-07-08).

Pure Python — no GPU, no model loading.
"""
import random

import music_channel.profiles as profiles


def _base_genre():
    return {
        "name": "test_genre",
        "music_prompt": "a chill test beat",
        # no ace_style -> single-prompt path
    }


class TestPromptAddPool:
    def test_no_pool_is_byte_identical_to_before(self):
        genre = _base_genre()
        caption = profiles.build_caption(genre, random.Random(0))
        assert caption == "a chill test beat"

    def test_with_pool_appends_a_member(self):
        genre = _base_genre()
        genre["prompt_add_pool"] = ["flavour a", "flavour b"]
        caption = profiles.build_caption(genre, random.Random(0))
        assert caption.startswith("a chill test beat, ")
        assert caption.split(", ")[-1] in genre["prompt_add_pool"]

    def test_different_seeds_can_pick_different_entries(self):
        genre = _base_genre()
        genre["prompt_add_pool"] = ["flavour a", "flavour b", "flavour c", "flavour d"]
        picks = {
            profiles.build_caption(genre, random.Random(seed)).split(", ")[-1]
            for seed in range(20)
        }
        assert len(picks) > 1
