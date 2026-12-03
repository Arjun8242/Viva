from __future__ import annotations

from backend.evals.retrieval_cases import check_labels, check_questions
from backend.evals.retrieval_metrics import Outcome, compare, score_question, summarise

A = {"source": "a.md", "heading": "A"}
B = {"source": "a.md", "heading": "B"}

OUTCOMES = [
    Outcome("d", "direct", raw=1.0, reached=1.0, rank=1, kept=4),
    Outcome("e", "direct", raw=1.0, reached=0.0, rank=2, kept=0),
    Outcome("b", "boundary", raw=1.0, reached=1.0, rank=1, kept=4),
    Outcome("u", "unanswerable", raw=0.0, reached=0.0, rank=None, kept=2),
    Outcome("v", "unanswerable", raw=0.0, reached=0.0, rank=None, kept=0),
]


def chunk(heading: str) -> dict:
    return {"text": "", "score": 0.7, "metadata": {"source": "a.md", "section": heading, "id": heading}}


def test_one_of_two_required_facts_counts_as_half():
    question = {"id": "q", "type": "multi", "expect_all": [[A], [B]]}
    outcome = score_question(question, [chunk("A"), chunk("C"), chunk("B")], [chunk("A")])
    assert (outcome.raw, outcome.reached, outcome.rank, outcome.kept) == (1.0, 0.5, 1, 1)


def test_any_accepted_label_answers_a_single_fact_question():
    question = {"id": "q", "type": "direct", "expect": [A, B]}
    chunks = [chunk("C"), chunk("B")]
    assert score_question(question, chunks, chunks).reached == 1.0


def test_evidence_below_the_top_four_is_ranked_but_not_found():
    question = {"id": "q", "type": "direct", "expect": [A]}
    ranked = [chunk("C")] * 4 + [chunk("A")]
    outcome = score_question(question, ranked, ranked[:4])
    assert (outcome.raw, outcome.reached, outcome.rank) == (0.0, 0.0, 5)


def test_an_unanswerable_question_records_how_many_chunks_got_through():
    outcome = score_question({"id": "q", "type": "unanswerable"}, [chunk("A"), chunk("B")], [chunk("A")])
    assert (outcome.raw, outcome.reached, outcome.rank, outcome.kept) == (0.0, 0.0, None, 1)


def test_the_headline_leaves_out_boundary_questions_and_false_passes_sit_beside_it():
    summary = summarise(OUTCOMES)
    assert summary["headline"] == {"n": 2, "reached": 0.5, "raw": 1.0, "mrr": 0.75, "false_refusals": ["e"]}
    assert summary["false_passes"] == {"n": 2, "ids": ["u"]}
    assert summary["types"]["boundary"]["n"] == 1


def test_summarising_no_questions_does_not_divide_by_zero():
    assert summarise([])["headline"] == {"n": 0, "reached": 0.0, "raw": 0.0, "mrr": 0.0, "false_refusals": []}


def test_comparing_runs_names_the_questions_fixed_and_broken():
    after = [
        Outcome("d", "direct", raw=1.0, reached=0.0, rank=1, kept=0),
        Outcome("e", "direct", raw=1.0, reached=1.0, rank=1, kept=4),
        Outcome("b", "boundary", raw=1.0, reached=0.0, rank=1, kept=0),
    ]
    assert compare(OUTCOMES, after) == (["e"], ["d"])


def test_the_question_file_rejects_a_missing_split_and_two_kinds_of_label():
    errors = check_questions([{"id": "q", "type": "direct", "query": "x", "expect": [A], "expect_all": [[A]]}])
    assert any("split" in error for error in errors)
    assert any("not both" in error for error in errors)


def test_each_question_type_takes_only_its_own_kind_of_label():
    base = {"query": "x", "split": "tune"}
    errors = check_questions([
        base | {"id": "multi", "type": "multi", "expect": [A]},
        base | {"id": "direct", "type": "direct", "expect_all": [[A]]},
        base | {"id": "unanswerable", "type": "unanswerable", "expect": [A]},
        base | {"id": "empty", "type": "multi", "expect_all": [[A], []]},
        base | {"id": "good", "type": "multi", "expect_all": [[A], [A, B]]},
    ])
    for bad in ("multi", "direct", "unanswerable", "empty"):
        assert any(f"({bad})" in error for error in errors)
    assert not any("(good)" in error for error in errors)


def test_every_fact_of_a_multi_question_must_match_a_real_chunk():
    question = {"id": "q", "type": "multi", "expect_all": [[A], [B]]}
    assert check_labels([question], [{"source": "a.md", "title": "A", "content": ""}]) == ["q: no chunk matches a.md / 'B'"]
