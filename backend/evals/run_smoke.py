"""Run the smoke set against the retriever.

    python -m backend.evals.run_smoke [--k 4] [--index data/kb_index.json] [--file backend/evals/smoke.yaml]

The retriever drops chunks below MIN_SCORE before returning them, which hides the
scores you need for tuning. So this runner turns the threshold off, fetches the raw
top-k once per question, and applies thresholds itself. It reports:
  1. pass/fail per question at the retriever's current MIN_SCORE
  2. a sweep over thresholds, and whether one threshold separates answerable from
     unanswerable questions
Exit code 1 if any counted question fails at the current threshold.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

from backend.evals.retrieval_cases import (
    ANSWERABLE,
    check_labels,
    check_questions,
    find_hit,
    load_questions,
)

SWEEP = [round(0.30 + 0.05 * i, 2) for i in range(11)]  # 0.30 .. 0.80
DEFAULT_FILE = Path(__file__).resolve().parent / "smoke.yaml"
DEFAULT_INDEX = Path(__file__).resolve().parents[2] / "data" / "kb_index.json"


# ---------------------------------------------------------------------------
# Scoring (pure functions, tested without the model)
# ---------------------------------------------------------------------------


def top_score(chunks: list[dict]) -> float:
    return max((c["score"] for c in chunks), default=0.0)


def evaluate(q: dict, chunks: list[dict], threshold: float) -> dict:
    """Judge one question at one threshold. passed is None for exploratory ones."""
    kept = [c for c in chunks if c["score"] >= threshold]
    if q["type"] == "exploratory":
        return {"passed": None, "rank": None, "score": top_score(chunks), "note": "inspect"}
    if q["type"] == "unanswerable":
        return {
            "passed": not kept,
            "rank": None,
            "score": top_score(chunks),
            "note": "" if not kept else f"returned '{kept[0]['metadata'].get('section')}'",
        }
    hit = find_hit(kept, q["expect"])
    if hit:
        return {"passed": True, "rank": hit[0], "score": hit[1]["score"], "note": ""}
    anywhere = find_hit(chunks, q["expect"])
    if anywhere:
        note = f"right chunk is rank {anywhere[0]} but scored {anywhere[1]['score']:.3f} < {threshold}"
    else:
        note = "right chunk not in top-k at all"
    return {"passed": False, "rank": None, "score": top_score(chunks), "note": note}


def sweep(questions: list[dict], results: dict[str, list[dict]]) -> dict:
    rows = []
    for t in SWEEP:
        ans = [evaluate(q, results[q["id"]], t)["passed"] for q in questions if q["type"] in ANSWERABLE]
        una = [evaluate(q, results[q["id"]], t)["passed"] for q in questions if q["type"] == "unanswerable"]
        rows.append({"t": t, "ans": sum(ans), "ans_n": len(ans), "una": sum(una), "una_n": len(una)})

    hit_scores, misses = {}, []
    for q in questions:
        if q["type"] in ANSWERABLE:
            hit = find_hit(results[q["id"]], q["expect"])
            (hit_scores.__setitem__(q["id"], hit[1]["score"]) if hit else misses.append(q["id"]))
    una_scores = {q["id"]: top_score(results[q["id"]]) for q in questions if q["type"] == "unanswerable"}

    lowest = min(hit_scores.items(), key=lambda kv: kv[1], default=None)
    highest = max(una_scores.items(), key=lambda kv: kv[1], default=None)
    window = None
    if lowest and highest and not misses and lowest[1] > highest[1]:
        window = (highest[1], lowest[1])
    return {"rows": rows, "lowest_hit": lowest, "highest_unanswerable": highest, "misses": misses, "window": window}


# ---------------------------------------------------------------------------
# Running against the real retriever
# ---------------------------------------------------------------------------


async def run(questions: list[dict], index: Path, k: int) -> tuple[dict[str, list[dict]], dict[str, str], float]:
    from backend.rag import retriever  # heavy import, kept out of module scope
    configured = retriever.MIN_SCORE
    await retriever.init_retriever(str(index))
    retriever.MIN_SCORE = 0.0  # see raw scores; thresholds are applied by this runner
    results = {}
    statuses = {}
    for q in questions:
        out = await retriever.retrieve(q["query"], top_k=k, topic=q.get("topic"))
        results[q["id"]] = out["chunks"]
        statuses[q["id"]] = out["status"]
    retriever.MIN_SCORE = configured
    return results, statuses, configured


def print_report(questions, results, statuses, threshold, k) -> int:
    print(f"\nSmoke set: {len(questions)} questions, top_k={k}, threshold={threshold}\n")
    failed = counted = 0
    for q in questions:
        r = evaluate(q, results[q["id"]], threshold)
        status = statuses[q["id"]]
        if r["passed"] is None:
            mark = "INFO"
        else:
            counted += 1
            mark = "PASS" if r["passed"] else "FAIL"
            failed += not r["passed"]

        print(f"{mark}  {q['id']:<28} {q['type']:<12} top={r['score']:.3f}  [{status}] {r['note']}")
        if r["passed"] is None or r["passed"] is False:
            for c in results[q["id"]][:3]:
                m = c["metadata"]
                print(f"        {c['score']:.3f}  {m.get('section')}  [{m.get('id')}]")
    print(f"\n{counted - failed}/{counted} counted questions pass at threshold {threshold}")

    s = sweep(questions, results)
    print("\nThreshold sweep (answerable retrieved / unanswerable rejected):")
    for row in s["rows"]:
        star = "  <- all pass" if row["ans"] == row["ans_n"] and row["una"] == row["una_n"] else ""
        print(f"  {row['t']:.2f}   {row['ans']}/{row['ans_n']}   {row['una']}/{row['una_n']}{star}")
    if s["misses"]:
        print(f"\nRetrieval misses (no threshold can fix these, look at the KB or chunking): {s['misses']}")
    if s["lowest_hit"] and s["highest_unanswerable"]:
        lq, lh = s["lowest_hit"], s["highest_unanswerable"]
        print(f"Lowest correct hit:        {lq[1]:.3f}  ({lq[0]})")
        print(f"Highest unanswerable top:  {lh[1]:.3f}  ({lh[0]})")
    if s["window"]:
        lo, hi = s["window"]
        print(f"Separable. Any threshold in ({lo:.3f}, {hi:.3f}) passes everything; midpoint {(lo + hi) / 2:.2f}.")
    elif s["lowest_hit"] and s["highest_unanswerable"]:
        print("Not cleanly separable with one threshold; see the two questions above.")
    return 1 if failed else 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Run the S6 smoke set.")
    p.add_argument("--file", type=Path, default=DEFAULT_FILE)
    p.add_argument("--index", type=Path, default=DEFAULT_INDEX)
    p.add_argument("--k", type=int, default=4, help="top_k to retrieve (default 4)")
    args = p.parse_args(argv)

    questions = load_questions(args.file)
    problems = check_questions(questions)
    if args.index.exists():
        raw = json.loads(args.index.read_text(encoding="utf-8"))
        problems += check_labels(questions, raw if isinstance(raw, list) else raw.get("chunks", []))
    else:
        problems.append(f"index not found: {args.index} (run python -m backend.kb.ingest first)")
    if problems:
        print("Fix these before running:\n  " + "\n  ".join(problems), file=sys.stderr)
        return 2

    results, statuses, threshold = asyncio.run(run(questions, args.index, args.k))
    return print_report(questions, results, statuses, threshold, args.k)


if __name__ == "__main__":
    sys.exit(main())
