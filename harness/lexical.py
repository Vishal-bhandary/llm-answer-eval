"""
Python port of the offline rubric scorer from the product repository
(ai-exam-mentor/src/lib/evaluator.ts).

It is here as the BASELINE. The question this repository asks is "how much
better is an LLM than a transparent lexical scorer, and where exactly", and
that needs the lexical scorer running on the same corpus under the same rubric.

Ported rather than re-invented: the behaviour below mirrors the TypeScript line
for line, including the 85% content ceiling, the question-echo strip, the
synonym alternation on `|`, and the directive penalty. A parity test in
tests/test_parity.py pins the two implementations to each other.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from corpus import Answer, Question
from rounding import half_up

STOP = {
    "the", "a", "an", "of", "and", "or", "in", "on", "to", "for", "is", "are", "was",
    "were", "be", "been", "it", "its", "as", "by", "with", "that", "this", "from",
    "at", "has", "have", "had", "but", "not", "their", "which", "these", "those",
}

EVALUATIVE = [
    "however", "nevertheless", "conversely", "critique", "criticis", "limitation",
    "shortcoming", "on the other hand", "although", "despite", "whereas", "tension",
    "trade-off", "tradeoff", "contested", "counter", "but ",
]
CONCLUSIVE = [
    "conclusion", "to conclude", "therefore", "thus", "the way forward", "going forward",
    "the agenda", "in sum", "verdict", "judgement", "judgment", "must", "should",
]
CRITICAL_DIRECTIVES = {"Critically examine", "Examine", "Analyse"}

OFFLINE_CONTENT_CEILING = 0.85


def normalise(s: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9\s-]", " ", s.lower())).strip()


def tokens(s: str) -> list[str]:
    return [t for t in normalise(s).split(" ") if len(t) > 2 and t not in STOP]


def word_count(s: str) -> int:
    return len([w for w in normalise(s).split(" ") if w])


def strip_question_echo(answer: str, question: str) -> str:
    q = set(tokens(question))
    if not q:
        return answer
    keep = []
    for sentence in re.split(r"(?<=[.!?])\s+", answer):
        t = tokens(sentence)
        if len(t) < 4:
            keep.append(sentence)
            continue
        if sum(1 for x in t if x in q) / len(t) < 0.7:
            keep.append(sentence)
    return " ".join(keep)


def evidences(answer_norm: str, concept: str) -> bool:
    if "|" in concept:
        return any(evidences(answer_norm, alt.strip()) for alt in concept.split("|"))
    toks = [t for t in normalise(concept).split(" ") if len(t) > 2 and t not in STOP]
    if not toks:
        return False
    if len(toks) == 1:
        return toks[0] in answer_norm
    first = toks[0]
    start = 0
    while True:
        idx = answer_norm.find(first, start)
        if idx == -1:
            return False
        window = answer_norm[max(0, idx - 20): idx + 60 + len(first)]
        if all(t in window for t in toks):
            return True
        start = idx + 1


@dataclass
class Signals:
    paragraphs: int
    has_intro: bool
    has_conclusion: bool
    evaluative_hits: int
    words: int
    within_limit: bool
    over_ratio: float


def signals(answer: str, q: Question) -> Signals:
    paras = [p.strip() for p in re.split(r"\n\s*\n", answer) if len(p.strip()) > 40]
    norm = normalise(answer)
    words = word_count(answer)
    tail = norm[int(len(norm) * 0.7):]
    return Signals(
        paragraphs=len(paras),
        has_intro=len(paras[0]) > 60 if paras else False,
        has_conclusion=any(c in tail for c in CONCLUSIVE),
        evaluative_hits=sum(1 for e in EVALUATIVE if e in norm),
        words=words,
        within_limit=words <= q.word_limit * 1.1,
        over_ratio=words / q.word_limit,
    )


def score(q: Question, a: Answer) -> dict[str, float]:
    """Returns {criterion_id: awarded}."""
    norm = normalise(strip_question_echo(a.text, q.text))
    sig = signals(a.text, q)
    out: dict[str, float] = {}

    for c in q.rubric:
        if not c.expected_concepts:
            s = 0.0
            if sig.paragraphs >= 3:
                s += 0.4
            elif sig.paragraphs >= 2:
                s += 0.2
            if sig.has_intro:
                s += 0.2
            if sig.has_conclusion:
                s += 0.3
            if sig.within_limit:
                s += 0.1
            fraction = min(1.0, s)
        else:
            hit = [k for k in c.expected_concepts if evidences(norm, k)]
            fraction = min(1.0, (len(hit) / len(c.expected_concepts)) / 0.7)
            if q.directive in CRITICAL_DIRECTIVES and sig.evaluative_hits == 0:
                fraction = min(fraction, 0.6)
            fraction = min(fraction, OFFLINE_CONTENT_CEILING)
        out[c.id] = half_up(fraction * c.weight)
    return out


def total(q: Question, a: Answer) -> float:
    return sum(score(q, a).values())


if __name__ == "__main__":
    from corpus import load_answers, load_questions, gold_total
    qs, answers = load_questions(), load_answers()
    print(f"{'answer':22} {'band':22} {'gold':>6} {'lexical':>8} {'err':>7}")
    print("-" * 68)
    for a in answers:
        q = qs[a.question_id]
        g, l = gold_total(q, a), total(q, a)
        print(f"{a.id:22} {a.band:22} {g:6.1f} {l:8.1f} {l - g:+7.1f}")
