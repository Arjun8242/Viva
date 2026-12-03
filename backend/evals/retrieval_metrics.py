from __future__ import annotations

from dataclasses import dataclass

from backend.evals.retrieval_cases import HEADLINE, evidence_groups, find_hit

TOP_K = 4


@dataclass(frozen=True)
class Outcome:
    id: str
    type: str
    raw: float
    reached: float
    rank: int | None
    kept: int


def evidence_share(chunks: list[dict], groups: list[list[dict]]) -> float:
    if not groups:
        return 0.0
    return sum(find_hit(chunks, group) is not None for group in groups) / len(groups)


def first_rank(ranked: list[dict], groups: list[list[dict]]) -> int | None:
    hits = [find_hit(ranked, group) for group in groups]
    return min((hit[0] for hit in hits if hit), default=None)


def score_question(question: dict, ranked: list[dict], kept: list[dict], k: int = TOP_K) -> Outcome:
    groups = evidence_groups(question)
    return Outcome(
        id=question["id"],
        type=question["type"],
        raw=evidence_share(ranked[:k], groups),
        reached=evidence_share(kept, groups),
        rank=first_rank(ranked, groups),
        kept=len(kept),
    )


def _average(values: list[float]) -> float:
    return sum(values) / len(values) if values else 0.0


def _totals(outcomes: list[Outcome]) -> dict:
    return {
        "n": len(outcomes),
        "reached": _average([o.reached for o in outcomes]),
        "raw": _average([o.raw for o in outcomes]),
        "mrr": _average([1 / o.rank if o.rank else 0.0 for o in outcomes]),
        "false_refusals": [o.id for o in outcomes if o.reached < o.raw],
    }


def summarise(outcomes: list[Outcome]) -> dict:
    unanswerable = [o for o in outcomes if o.type == "unanswerable"]
    types = sorted({o.type for o in outcomes})
    return {
        "headline": _totals([o for o in outcomes if o.type in HEADLINE]),
        "false_passes": {"n": len(unanswerable), "ids": [o.id for o in unanswerable if o.kept]},
        "types": {kind: _totals([o for o in outcomes if o.type == kind]) for kind in types},
    }


def compare(before: list[Outcome], after: list[Outcome]) -> tuple[list[str], list[str]]:
    earlier = {o.id: o.reached for o in before}
    shared = [o for o in after if o.type in HEADLINE and o.id in earlier]
    fixed = [o.id for o in shared if o.reached > earlier[o.id]]
    broken = [o.id for o in shared if o.reached < earlier[o.id]]
    return fixed, broken
