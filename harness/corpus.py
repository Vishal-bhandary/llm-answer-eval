"""Loading, gold-score derivation and validation for the answer corpus."""

from __future__ import annotations

import json
import pathlib
from dataclasses import dataclass

from rounding import half_up

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "data"

BANDS = ["A_strong", "B_missing_criterion", "C_unstructured", "D_keyword_stuffed", "E_weak"]


@dataclass(frozen=True)
class Criterion:
    id: str
    label: str
    weight: float
    descriptor: str
    expected_concepts: list[str]


@dataclass(frozen=True)
class Question:
    id: str
    paper: str
    marks: int
    word_limit: int
    directive: str
    text: str
    rubric: list[Criterion]
    model_answer: str

    @property
    def total(self) -> float:
        return sum(c.weight for c in self.rubric)


@dataclass(frozen=True)
class Answer:
    id: str
    question_id: str
    band: str
    text: str
    construction: dict[str, float]
    construction_note: str


def load_questions() -> dict[str, Question]:
    raw = json.loads((DATA / "rubrics.json").read_text(encoding="utf-8"))
    out = {}
    for q in raw:
        out[q["id"]] = Question(
            id=q["id"], paper=q["paper"], marks=q["marks"], word_limit=q["wordLimit"],
            directive=q["directive"], text=q["text"], model_answer=q["modelAnswer"],
            rubric=[Criterion(c["id"], c["label"], c["weight"], c["descriptor"], c["expectedConcepts"])
                    for c in q["rubric"]],
        )
    return out


def load_answers() -> list[Answer]:
    out = []
    for path in sorted((DATA / "answers").glob("*.json")):
        blob = json.loads(path.read_text(encoding="utf-8"))
        for a in blob["answers"]:
            out.append(Answer(
                id=a["id"], question_id=blob["questionId"], band=a["band"],
                text=a["text"], construction=a["construction"],
                construction_note=a["constructionNote"],
            ))
    return out


def gold_scores(q: Question, a: Answer) -> dict[str, float]:
    """
    Gold is DERIVED from the construction spec, not rated after the fact.

    Each answer was written to satisfy a declared coverage per criterion, where
    coverage means "the proportion of what the criterion's descriptor asks for
    that this answer substantively delivers" — substantively, not by mention.
    The mark is coverage x weight, rounded to the nearest half mark because
    that is the granularity a real examiner works in.

    This is the methodological core of the repository. It means the reference
    scores are not one rater's opinion that a second rater might reasonably
    dispute; they are a property of how each answer was built. What a scorer is
    then measured on is whether it recovers the construction.
    """
    return {c.id: half_up(a.construction[c.id] * c.weight) for c in q.rubric}


def gold_total(q: Question, a: Answer) -> float:
    return sum(gold_scores(q, a).values())


def validate() -> list[str]:
    """Structural checks on the corpus. Run by CI."""
    qs, errs = load_questions(), []
    answers = load_answers()

    for a in answers:
        q = qs.get(a.question_id)
        if q is None:
            errs.append(f"{a.id}: unknown question {a.question_id}")
            continue
        declared = set(a.construction)
        expected = {c.id for c in q.rubric}
        if declared != expected:
            errs.append(f"{a.id}: construction keys {sorted(declared)} != rubric {sorted(expected)}")
        for k, v in a.construction.items():
            if not 0.0 <= v <= 1.0:
                errs.append(f"{a.id}: coverage {k}={v} outside [0,1]")
        if a.band not in BANDS:
            errs.append(f"{a.id}: unknown band {a.band}")
        if not a.construction_note.strip():
            errs.append(f"{a.id}: empty constructionNote")
        wc = len(a.text.split())
        if wc < 80:
            errs.append(f"{a.id}: only {wc} words")

    by_q = {}
    for a in answers:
        by_q.setdefault(a.question_id, []).append(a.band)
    for qid, bands in by_q.items():
        if sorted(bands) != sorted(BANDS):
            errs.append(f"{qid}: bands {sorted(bands)} != {sorted(BANDS)}")

    # The design requires the bands to separate on gold. If band A does not
    # outscore band E on a question, the corpus does not test what it claims to.
    for qid, q in qs.items():
        g = {a.band: gold_total(q, a) for a in answers if a.question_id == qid}
        if not g:
            continue
        if g["A_strong"] <= g["E_weak"]:
            errs.append(f"{qid}: A_strong ({g['A_strong']}) does not exceed E_weak ({g['E_weak']})")
        if g["A_strong"] <= g["D_keyword_stuffed"]:
            errs.append(f"{qid}: A_strong ({g['A_strong']}) does not exceed D_keyword_stuffed ({g['D_keyword_stuffed']})")
    return errs


if __name__ == "__main__":
    import sys
    qs = load_questions()
    answers = load_answers()
    errs = validate()
    print(f"{len(qs)} questions, {len(answers)} answers\n")
    hdr = f"{'answer':22} {'band':22} {'gold':>6} {'of':>4}  {'%':>5}"
    print(hdr); print("-" * len(hdr))
    for a in answers:
        q = qs[a.question_id]
        g = gold_total(q, a)
        print(f"{a.id:22} {a.band:22} {g:6.1f} {q.total:4.0f}  {100*g/q.total:4.0f}%")
    print()
    for band in BANDS:
        vals = [100 * gold_total(qs[a.question_id], a) / qs[a.question_id].total
                for a in answers if a.band == band]
        print(f"  {band:22} mean gold {sum(vals)/len(vals):5.1f}%   range {min(vals):.0f}-{max(vals):.0f}%")
    if errs:
        print("\nVALIDATION ERRORS:")
        for e in errs:
            print("  -", e)
        sys.exit(1)
    print("\ncorpus valid")
