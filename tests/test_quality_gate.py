"""Decision-logic checks for the autonomous quality gate (no models — feeds synthetic scored takes)."""
from music_channel.quality_gate import _decide, gate_params


def _t(file, pq, veto=False):
    return {"file": file, "PQ": pq, "veto": veto, "veto_reason": "broke" if veto else ""}


class TestDecide:
    def test_floor_passes_above_rejects_below(self):
        takes = [_t("a", 8.2), _t("b", 8.0), _t("c", 7.93), _t("d", 7.4)]
        passers, relaxed = _decide(takes, pq_floor=7.9, keep_frac=0.35, min_keep=2)
        assert {t["file"] for t in passers} == {"a", "b", "c"}   # the 3 at/above 7.9
        assert not relaxed

    def test_vetoed_never_passes_even_if_highest_pq(self):
        takes = [_t("clip", 9.9, veto=True), _t("ok", 8.0)]
        passers, _ = _decide(takes, pq_floor=7.9, keep_frac=0.35, min_keep=2)
        assert {t["file"] for t in passers} == {"ok"}

    def test_leeway_keeps_best_when_none_clear_floor(self):
        # all below floor → never return empty; keep max(min_keep, ceil(keep_frac*N)) best, flagged.
        takes = [_t(str(i), 7.0 + i * 0.05) for i in range(6)]   # 7.00..7.25, floor 7.9
        passers, relaxed = _decide(takes, pq_floor=7.9, keep_frac=0.5, min_keep=2)
        assert relaxed and len(passers) == 3                     # ceil(0.5*6)=3
        assert passers[0]["PQ"] >= passers[-1]["PQ"]             # sorted best-first

    def test_all_vetoed_returns_empty(self):
        takes = [_t("x", 9.0, veto=True), _t("y", 9.0, veto=True)]
        passers, relaxed = _decide(takes, pq_floor=7.9, keep_frac=0.35, min_keep=2)
        assert passers == [] and not relaxed

    def test_techno_floor_calibrated(self):
        assert gate_params("progressive_techno")["pq_floor"] == 7.85   # calibrated by ear 2026-07-01
        assert gate_params("some_unknown_genre")["pq_floor"] == gate_params(None)["pq_floor"]

    def test_dnb_floors(self):
        # Ear-calibrated per profile: liquid_dnb tightened to 7.90; atmospheric to 7.80 (renders softer).
        assert gate_params("liquid_dnb")["pq_floor"] == 7.90
        assert gate_params("liquid_dnb_male_pendulum")["pq_floor"] == 7.85
        assert gate_params("liquid_dnb_atmospheric")["pq_floor"] == 7.80

    def test_citypop_floor(self):
        # City pop scores clean/high on PQ; floor seeded well above DnB. Mallsoft calibrated by ear at 7.95.
        assert gate_params("citypop")["pq_floor"] == 8.15
        assert gate_params("citypop_mallsoft")["pq_floor"] == 7.95

    def test_vocal_floor_overrides_when_singing(self):
        # DnB sung takes cluster higher on PQ → separate vocal floor 8.08 (by ear); instr stays 7.90.
        assert gate_params("liquid_dnb")["pq_floor"] == 7.90
        assert gate_params("liquid_dnb", vocal=True)["pq_floor"] == 8.08
        # a genre with no vocal floor set falls back to its instrumental floor even when vocal=True
        assert gate_params("citypop", vocal=True)["pq_floor"] == 8.15
