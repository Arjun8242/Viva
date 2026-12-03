from __future__ import annotations

from pathlib import Path

import yaml

HEADLINE = frozenset({"direct", "paraphrase", "skill", "followup", "multi", "speech"})
ANSWERABLE = HEADLINE | {"boundary"}
TYPES = ANSWERABLE | {"unanswerable", "exploratory"}
SPLITS = frozenset({"tune", "holdout"})


def load_questions(path: Path) -> list[dict]:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise TypeError(f"{path}: top level must be a list of questions")
    return data


def evidence_groups(question: dict) -> list[list[dict]]:
    if question.get("expect_all"):
        return question["expect_all"]
    return [question["expect"]] if question.get("expect") else []


def check_questions(questions: list[dict]) -> list[str]:
    errors: list[str] = []
    seen: set[str | None] = set()
    for index, question in enumerate(questions):
        label = f"question {index} ({question.get('id', '?')})"
        errors += [f"{label}: {problem}" for problem in _field_problems(question, seen) + _label_problems(question)]
        seen.add(question.get("id"))
    return errors


def _field_problems(question: dict, seen: set[str | None]) -> list[str]:
    problems = []
    if not question.get("id"):
        problems.append("missing id")
    elif question["id"] in seen:
        problems.append("duplicate id")
    if not str(question.get("query", "")).strip():
        problems.append("missing query")
    if question.get("type") not in TYPES:
        problems.append(f"type must be one of {sorted(TYPES)}")
    if question.get("split") not in SPLITS:
        problems.append(f"split must be one of {sorted(SPLITS)}")
    return problems


def _label_problems(question: dict) -> list[str]:
    kind, expect, expect_all = question.get("type"), question.get("expect"), question.get("expect_all")
    if kind not in TYPES:
        return []
    if expect and expect_all:
        return ["use expect or expect_all, not both"]
    if kind not in ANSWERABLE and (expect or expect_all):
        return [f"type '{kind}' must not have expect or expect_all"]
    if kind == "multi" and not expect_all:
        return ["type 'multi' needs a non-empty 'expect_all' list"]
    if kind in ANSWERABLE - {"multi"} and not expect:
        return ["needs a non-empty 'expect' list"]
    groups = evidence_groups(question)
    if not all(groups):
        return ["each fact in expect_all needs at least one evidence"]
    if any(not evidence.get("source") or not evidence.get("heading") for group in groups for evidence in group):
        return ["each evidence needs source and heading"]
    return []


def title_matches(title: str, heading: str) -> bool:
    t, h = title.lower().strip(), heading.lower().strip()
    return t == h or t.endswith(" > " + h)


def chunk_matches(chunk: dict, expect: dict) -> bool:
    meta = chunk.get("metadata", {})
    if meta.get("source") != expect["source"]:
        return False
    if not title_matches(meta.get("section", ""), expect["heading"]):
        return False
    text = chunk.get("text", "").lower()
    return all(word.lower() in text for word in expect.get("contains", []))


def find_hit(chunks: list[dict], expect: list[dict]) -> tuple[int, dict] | None:
    for rank, chunk in enumerate(chunks, start=1):
        if any(chunk_matches(chunk, evidence) for evidence in expect):
            return rank, chunk
    return None


def check_labels(questions: list[dict], records: list[dict]) -> list[str]:
    chunks = [
        {"text": record.get("content", ""), "metadata": {"source": record.get("source"), "section": record.get("title", "")}}
        for record in records
    ]
    return [
        f"{question['id']}: no chunk matches {evidence['source']} / '{evidence['heading']}'"
        for question in questions
        for group in evidence_groups(question)
        for evidence in group
        if find_hit(chunks, [evidence]) is None
    ]
