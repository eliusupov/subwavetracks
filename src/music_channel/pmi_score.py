"""ACE-native "Global Quality Score" as a pass/fail generation gate.

Reuses ACE-Step's OWN scorer (``acestep.core.scoring.lm_score``) — no new model,
no new dependency. The score is the PMI-based reward the ACE UI shows as
"Global Quality Score" (caption 50% / lyrics 30% / metadata 20%, renormalized
when a component is missing). The DiT lyric-alignment lines the UI also prints
are NOT part of this Global, so we skip them (no latent tensors needed).

Instrument-aware evaluation (user 2026-07-01): an INSTRUMENTAL take is graded on
caption + metadata only — we pass ``lyrics=""`` and drop the ``language``
condition, so the reward's own renormalization ignores lyrics/language the track
never sings (caption -> 0.71, metadata -> 0.29). A VOCAL take uses the full
formula. Same threshold, different evaluation.

Runs INSIDE ``.venv-ace15`` (needs the loaded ACE LLM handler + the in-memory
``audio_codes`` from generation), so it's called from ``ace15.generate_one``,
never from the cross-venv orchestrator.
"""
from __future__ import annotations


def score_take(llm, audio_codes: str, caption: str, lyrics: str,
               lm_metadata: dict | None, *, instrumental: bool,
               score_scale: float = 0.1) -> tuple[float, dict]:
    """Return (global_score in 0-1, per-condition scores). Higher = better.

    ``global_score`` is -1.0 when it can't be computed (no LM codes / no
    conditions) so the caller can distinguish "unscorable" from a real low score.
    """
    from acestep.core.scoring.lm_score import (
        calculate_pmi_score_per_condition,
        calculate_reward_score,
    )
    if not audio_codes or not str(audio_codes).strip():
        return -1.0, {}   # cover/no-LM path: nothing to score against

    scores, _native_global, _status = calculate_pmi_score_per_condition(
        llm_handler=llm,
        audio_codes=audio_codes,
        caption=caption or "",
        lyrics="" if instrumental else (lyrics or ""),   # don't grade an instr on lyrics
        metadata=lm_metadata or {},
        temperature=1.0,
        topk=10,
        score_scale=score_scale,
    )
    if instrumental:
        scores.pop("lyrics", None)      # belt-and-braces (lyrics="" already skips it)
        scores.pop("language", None)    # instr isn't graded on a vocal language
    if not scores:
        return -1.0, {}
    global_score, _breakdown = calculate_reward_score(scores)
    return global_score, scores


def _self_check() -> None:
    """Validate our reward reimpl against the user's reported ACE UI run.

    Reported per-condition scores (an instrumental scored WITH lyrics, which is
    what we're fixing): the native Global was 0.4283; dropping lyrics + language
    (instrumental mode) must give 0.5733.
    """
    from acestep.core.scoring.lm_score import calculate_reward_score

    reported = {
        "bpm": 0.8667, "caption": 0.5000, "duration": 0.7909,
        "keyscale": 0.6500, "language": 0.6750, "lyrics": 0.1009,
        "timesignature": 0.7182,
    }
    full, _ = calculate_reward_score(dict(reported))
    assert abs(full - 0.4283) < 1e-3, f"full reward {full:.4f} != 0.4283"

    instr = {k: v for k, v in reported.items() if k not in ("lyrics", "language")}
    instr_global, _ = calculate_reward_score(instr)
    assert abs(instr_global - 0.5733) < 1e-3, f"instr reward {instr_global:.4f} != 0.5733"
    print(f"OK  full={full:.4f}  instrumental={instr_global:.4f}")


if __name__ == "__main__":
    _self_check()
