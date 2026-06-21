"""Hand-checked fixtures + brute-force verification for the MCDA layer.

The point of this file: prove the deterministic layer is correct *without any
LLM in the loop*. The closed-form sensitivity is cross-checked against a
brute-force sweep, so the "what flips it" number is auditable.
"""

from __future__ import annotations

import copy

import pytest

from app import mcda

# --------------------------------------------------------------------------- #
# Flagship fixture: drop (C1) / college (C2) / partial drop (C3)
# Criteria: security, growth, autonomy, social
# Scores are constant-sum per criterion (each row sums to 100).
# --------------------------------------------------------------------------- #
ROUTES = ["C1", "C2", "C3"]


@pytest.fixture
def flagship():
    weights = {"security": 40, "growth": 30, "autonomy": 20, "social": 10}
    scores = {
        # security: college safest
        "security": {"C1": 20, "C2": 60, "C3": 20},
        # growth: drop has biggest upside
        "growth": {"C1": 55, "C2": 25, "C3": 20},
        # autonomy: drop most autonomous
        "autonomy": {"C1": 60, "C2": 15, "C3": 25},
        # social: college keeps you with peers
        "social": {"C1": 15, "C2": 55, "C3": 30},
    }
    return ROUTES, weights, scores


# --------------------------------------------------------------------------- #
# Normalisation
# --------------------------------------------------------------------------- #
def test_normalize_weights_sums_to_one(flagship):
    _, weights, _ = flagship
    w = mcda.normalize_weights(weights)
    assert pytest.approx(sum(w.values())) == 1.0
    assert pytest.approx(w["security"]) == 0.40


def test_normalize_scores_rows_sum_to_one(flagship):
    _, _, scores = flagship
    s = mcda.normalize_scores(scores)
    for k, row in s.items():
        assert pytest.approx(sum(row.values())) == 1.0


def test_normalization_robust_to_off_100_totals():
    # User allocates 90 total -> still normalised correctly.
    w = mcda.normalize_weights({"a": 45, "b": 45})
    assert pytest.approx(w["a"]) == 0.5


def test_zero_weights_fall_back_to_uniform():
    w = mcda.normalize_weights({"a": 0, "b": 0})
    assert pytest.approx(w["a"]) == 0.5


# --------------------------------------------------------------------------- #
# Scoring + winner (hand-computed)
# --------------------------------------------------------------------------- #
def test_score_all_matches_hand_computation(flagship):
    routes, weights, scores = flagship
    values = mcda.score_all(routes, weights, scores)
    # V(C1) = .4*.20 + .3*.55 + .2*.60 + .1*.15 = .08+.165+.12+.015 = .380
    # V(C2) = .4*.60 + .3*.25 + .2*.15 + .1*.55 = .24+.075+.03+.055 = .400
    # V(C3) = .4*.20 + .3*.20 + .2*.25 + .1*.30 = .08+.06+.05+.03  = .220
    assert pytest.approx(values["C1"], abs=1e-9) == 0.380
    assert pytest.approx(values["C2"], abs=1e-9) == 0.400
    assert pytest.approx(values["C3"], abs=1e-9) == 0.220


def test_winner_is_college(flagship):
    routes, weights, scores = flagship
    values = mcda.score_all(routes, weights, scores)
    assert mcda.winner(values) == "C2"


def test_winner_tie_break_is_deterministic():
    # C1 and C2 tie exactly -> lower route number wins, deterministically.
    values = {"C1": 0.5, "C2": 0.5, "C3": 0.1}
    assert mcda.winner(values) == "C1"


def test_dominant_factor_of_winner(flagship):
    routes, weights, scores = flagship
    values = mcda.score_all(routes, weights, scores)
    r_star = mcda.winner(values)
    k_dom, contribution = mcda.dominant_factor(r_star, weights, scores)
    # C2 contributions: security .24, growth .075, autonomy .03, social .055
    assert k_dom == "security"
    assert pytest.approx(contribution, abs=1e-9) == 0.24


# --------------------------------------------------------------------------- #
# Sensitivity — closed form vs brute force
# --------------------------------------------------------------------------- #
def _brute_force_flip(routes, weights, scores, step=0.05):
    """Sweep every ordered (i, j) pair and increasing delta; return the
    smallest delta (and pair/challenger) at which the winner changes."""
    base_values = mcda.score_all(routes, weights, scores)
    r_star = mcda.winner(base_values)
    crits = list(weights.keys())
    best = None
    for ki in crits:
        for kj in crits:
            if ki == kj:
                continue
            delta = step
            while delta <= weights[ki] + 1e-9:
                w2 = copy.deepcopy(weights)
                w2[ki] -= delta
                w2[kj] += delta
                v2 = mcda.score_all(routes, w2, scores)
                new_winner = mcda.winner(v2)
                if new_winner != r_star:
                    if best is None or delta < best[0]:
                        best = (delta, ki, kj, new_winner)
                    break
                delta += step
    return best


def test_sensitivity_matches_brute_force(flagship):
    routes, weights, scores = flagship
    flip = mcda.sensitivity(routes, weights, scores)
    assert flip.feasible
    brute = _brute_force_flip(routes, weights, scores, step=0.05)
    assert brute is not None
    bf_delta, bf_i, bf_j, bf_challenger = brute
    # Closed-form delta should be <= brute-force delta (brute steps overshoot)
    # and within one step of it.
    assert flip.delta <= bf_delta + 1e-9
    assert bf_delta - flip.delta <= 0.05 + 1e-9


def test_sensitivity_flip_actually_overturns_winner(flagship):
    """Apply the closed-form transfer and confirm the winner really flips."""
    routes, weights, scores = flagship
    flip = mcda.sensitivity(routes, weights, scores)
    base = mcda.winner(mcda.score_all(routes, weights, scores))

    # At delta* the challenger reaches parity / takes the lead.
    w_at = copy.deepcopy(weights)
    w_at[flip.from_criterion] -= flip.delta
    w_at[flip.to_criterion] += flip.delta
    values_at = mcda.score_all(routes, w_at, scores)
    assert values_at[flip.challenger] >= values_at[base] - 1e-6

    # Just below delta* the incumbent still leads (the threshold is tight).
    w_below = copy.deepcopy(weights)
    w_below[flip.from_criterion] -= max(flip.delta - 0.5, 0.0)
    w_below[flip.to_criterion] += max(flip.delta - 0.5, 0.0)
    values_below = mcda.score_all(routes, w_below, scores)
    assert mcda.winner(values_below) == base


def test_sensitivity_infeasible_when_winner_dominates():
    """A route that wins every criterion can't be flipped by reweighting."""
    routes = ["C1", "C2"]
    weights = {"a": 50, "b": 50}
    scores = {
        "a": {"C1": 90, "C2": 10},
        "b": {"C1": 80, "C2": 20},
    }
    flip = mcda.sensitivity(routes, weights, scores)
    assert flip.feasible is False
    assert flip.delta == float("inf")


# --------------------------------------------------------------------------- #
# Full report
# --------------------------------------------------------------------------- #
def test_report_is_json_serializable_even_when_no_flip():
    """Even allocations make every route tie -> no feasible flip -> delta=inf
    internally. report() must still be JSON-safe (regression: inf broke /score)."""
    import json

    routes = ["C1", "C2", "C3"]
    weights = {"a": 50, "b": 50}
    scores = {  # every route identical under every criterion
        "a": {"C1": 33, "C2": 33, "C3": 33},
        "b": {"C1": 33, "C2": 33, "C3": 33},
    }
    rep = mcda.report(routes, weights, scores)
    assert rep["flip"]["feasible"] is False
    assert rep["flip"]["delta"] is None
    json.dumps(rep)  # must not raise


def test_report_shape(flagship):
    routes, weights, scores = flagship
    rep = mcda.report(routes, weights, scores)
    assert rep["winner"] == "C2"
    assert rep["runner_up"] == "C1"
    assert rep["ranking"] == ["C2", "C1", "C3"]
    assert rep["dominant_factor"]["criterion"] == "security"
    assert rep["flip"]["feasible"] is True
    assert pytest.approx(rep["margin"], abs=1e-9) == 0.020


# --------------------------------------------------------------------------- #
# Degenerate inputs must never raise — /api/score is public (regression).
# --------------------------------------------------------------------------- #
def test_report_handles_empty_weights_and_scores():
    rep = mcda.report(["C1", "C2"], {}, {})
    assert rep["winner"] in ("C1", "C2")  # still picks a (tied) winner
    assert rep["dominant_factor"]["criterion"] == ""
    assert rep["flip"]["feasible"] is False


def test_report_handles_no_routes():
    rep = mcda.report([], {}, {})
    assert rep["winner"] == "" and rep["ranking"] == [] and rep["values"] == {}


def test_dominant_factor_empty_is_safe():
    assert mcda.dominant_factor("C1", {}, {}) == ("", 0.0)
    assert mcda.winner({}) == ""
