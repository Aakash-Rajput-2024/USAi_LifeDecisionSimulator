"""Deterministic MCDA layer (Step 4).

Every number the product shows originates here or from a user allocation.
No LLM ever reaches this module. Pure functions, fully unit-testable.

Conventions
-----------
- ``routes``: list of route ids, e.g. ["C1", "C2", "C3"].
- ``criteria``: list of criterion ids, e.g. ["k1", ..., "k5"].
- ``scores[k][r]``: raw points the user allocated to route ``r`` under
  criterion ``k``. Constant-sum per criterion: ``sum_r scores[k][r] == 100``.
- ``weights[k]``: raw points the user allocated to criterion ``k``.
  Constant-sum across criteria: ``sum_k weights[k] == 100``.

Normalisation divides by the actual sum, so the math is robust even if a
user's allocation does not land exactly on 100.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

Scores = dict[str, dict[str, float]]  # scores[criterion][route] -> points
Weights = dict[str, float]  # weights[criterion] -> points

EPS = 1e-9


# --------------------------------------------------------------------------- #
# Normalisation
# --------------------------------------------------------------------------- #
def normalize_weights(weights: Weights) -> Weights:
    """Return weights as fractions summing to 1 (divide by their total)."""
    total = sum(weights.values())
    if total <= EPS:
        n = len(weights)
        return {k: 1.0 / n for k in weights} if n else {}
    return {k: v / total for k, v in weights.items()}


def normalize_scores(scores: Scores) -> Scores:
    """Return per-criterion score rows as fractions summing to 1."""
    out: Scores = {}
    for k, row in scores.items():
        total = sum(row.values())
        if total <= EPS:
            n = len(row)
            out[k] = {r: 1.0 / n for r in row} if n else {}
        else:
            out[k] = {r: v / total for r, v in row.items()}
    return out


# --------------------------------------------------------------------------- #
# Core scoring
# --------------------------------------------------------------------------- #
def route_value(route: str, w_hat: Weights, s_hat: Scores) -> float:
    """V(r) = sum_k  w_hat[k] * s_hat[k][r]   (weights & scores pre-normalised)."""
    return sum(w_hat[k] * s_hat[k].get(route, 0.0) for k in w_hat)


def score_all(routes: list[str], weights: Weights, scores: Scores) -> dict[str, float]:
    """Weighted-sum MCDA value for every route. Returns {route: V(r)}."""
    w_hat = normalize_weights(weights)
    s_hat = normalize_scores(scores)
    return {r: route_value(r, w_hat, s_hat) for r in routes}


def winner(values: dict[str, float]) -> str:
    """argmax route. Ties broken by route id for determinism."""
    if not values:
        return ""
    return max(values, key=lambda r: (values[r], -_rank(r)))


def _rank(route_id: str) -> int:
    """Stable numeric key from a route id like 'C2' -> 2 (fallback: 0)."""
    digits = "".join(ch for ch in route_id if ch.isdigit())
    return int(digits) if digits else 0


def dominant_factor(
    winning_route: str, weights: Weights, scores: Scores
) -> tuple[str, float]:
    """Criterion contributing most to the winner's score.

    k_dom = argmax_k ( w_hat[k] * s_hat[k][r*] ). Returns (criterion_id, contribution).
    """
    w_hat = normalize_weights(weights)
    s_hat = normalize_scores(scores)
    contributions = {
        k: w_hat[k] * s_hat.get(k, {}).get(winning_route, 0.0) for k in w_hat
    }
    if not contributions:
        return "", 0.0
    k_dom = max(contributions, key=lambda k: contributions[k])
    return k_dom, contributions[k_dom]


# --------------------------------------------------------------------------- #
# Sensitivity — "what flips your decision" (#2)
# --------------------------------------------------------------------------- #
@dataclass
class Flip:
    """The cheapest weight transfer that overturns the current winner."""

    from_criterion: str  # k_i, points moved OUT of here
    to_criterion: str  # k_j, points moved INTO here
    delta: float  # points to transfer (in 0..100 weight scale)
    challenger: str  # route that takes the lead after the transfer
    incumbent: str  # the current winner being overturned
    feasible: bool  # False => no single pairwise transfer flips it

    def as_dict(self) -> dict:
        # delta is +inf when no single transfer flips the winner; inf is not
        # JSON-compliant, so emit null in that case (feasible=False signals it).
        delta = round(self.delta, 2) if (self.feasible and math.isfinite(self.delta)) else None
        return {
            "from_criterion": self.from_criterion,
            "to_criterion": self.to_criterion,
            "delta": delta,
            "challenger": self.challenger,
            "incumbent": self.incumbent,
            "feasible": self.feasible,
        }


def sensitivity(
    routes: list[str], weights: Weights, scores: Scores
) -> Flip:
    """Closed-form pairwise minimum-transfer sensitivity (weights-only).

    Transferring ``delta`` points from criterion ``i`` to ``j`` changes a
    route's value by ``(delta/100) * (s_hat[j][r] - s_hat[i][r])`` because V is
    linear in the weights. A challenger r' overtakes the winner r* when::

        A = (s_hat[j][r'] - s_hat[i][r']) - (s_hat[j][r*] - s_hat[i][r*])
        B = V(r*) - V(r')                                   # >= 0
        delta*(i->j, r') = 100 * B / A   if A > 0 and 100*B/A <= weights[i]
                         = infeasible      otherwise

    The flip is the minimum delta* over all ordered criterion pairs and all
    challengers. Cost O(m^2 * n). The returned pair *is* the key untested
    assumption (Hop F phrases it).
    """
    w_hat = normalize_weights(weights)
    s_hat = normalize_scores(scores)
    values = {r: route_value(r, w_hat, s_hat) for r in routes}
    r_star = winner(values)
    crits = list(weights.keys())

    best: Flip | None = None
    for ki in crits:
        avail = weights[ki]  # can't move more points than ki currently holds
        if avail <= EPS:
            continue
        for kj in crits:
            if kj == ki:
                continue
            for rp in routes:
                if rp == r_star:
                    continue
                a = (s_hat[kj].get(rp, 0.0) - s_hat[ki].get(rp, 0.0)) - (
                    s_hat[kj].get(r_star, 0.0) - s_hat[ki].get(r_star, 0.0)
                )
                if a <= EPS:
                    continue  # this transfer never lets rp catch r*
                b = values[r_star] - values[rp]  # >= 0
                delta = 100.0 * b / a
                if delta > avail + EPS:
                    continue  # not enough points available in ki
                if best is None or delta < best.delta - EPS:
                    best = Flip(
                        from_criterion=ki,
                        to_criterion=kj,
                        delta=delta,
                        challenger=rp,
                        incumbent=r_star,
                        feasible=True,
                    )

    if best is None:
        return Flip(
            from_criterion="",
            to_criterion="",
            delta=math.inf,
            challenger="",
            incumbent=r_star,
            feasible=False,
        )
    return best


# --------------------------------------------------------------------------- #
# Full deterministic report (what the API hands the UI)
# --------------------------------------------------------------------------- #
def report(routes: list[str], weights: Weights, scores: Scores) -> dict:
    """One call -> values, ranking, winner, dominant factor, and the flip.

    Degenerate inputs (no routes, or no weights/criteria) return a safe empty
    report instead of raising — the public ``/api/score`` endpoint must never 500.
    """
    if not routes:
        return {
            "values": {},
            "ranking": [],
            "winner": "",
            "runner_up": None,
            "margin": None,
            "dominant_factor": {"criterion": "", "contribution": 0.0},
            "flip": Flip("", "", math.inf, "", "", feasible=False).as_dict(),
        }
    values = score_all(routes, weights, scores)
    r_star = winner(values)
    k_dom, contribution = dominant_factor(r_star, weights, scores)
    flip = sensitivity(routes, weights, scores)
    ranking = sorted(routes, key=lambda r: values[r], reverse=True)
    runner_up = ranking[1] if len(ranking) > 1 else None
    margin = (values[r_star] - values[runner_up]) if runner_up else None
    return {
        "values": {r: round(values[r], 4) for r in routes},
        "ranking": ranking,
        "winner": r_star,
        "runner_up": runner_up,
        "margin": round(margin, 4) if margin is not None else None,
        "dominant_factor": {"criterion": k_dom, "contribution": round(contribution, 4)},
        "flip": flip.as_dict(),
    }
