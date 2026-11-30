"""
Runnable scoring harness against the real Anthropic API.

The scores committed in data/llm_scores.json were NOT produced by this script —
they were produced by Claude Opus 5 in-session, which docs/methodology.md
describes along with everything that confounds. This script exists so that
anyone with an API key can reproduce the study properly, with real sampling,
real variance across runs, and a model that has not seen the construction
specs.

That is the honest state of the repository: the finding is reproducible in
principle and has not yet been reproduced through the API.

Usage:
    export ANTHROPIC_API_KEY=sk-ant-...
    python score_api.py --prompt v3 --out ../results/api_scores_v3.json
    python score_api.py --prompt v3 --repeats 3      # measure run-to-run variance
"""

from __future__ import annotations

import argparse
import json
import pathlib
import sys
import time

import anthropic
from pydantic import BaseModel, Field

from corpus import Answer, Question, load_answers, load_questions

ROOT = pathlib.Path(__file__).resolve().parent.parent
MODEL = "claude-opus-5-5"


class CriterionMark(BaseModel):
    criterion_id: str = Field(description="The id of the rubric criterion, copied exactly")
    awarded: float = Field(description="Marks awarded, in increments of 0.5, never above the criterion maximum")
    quote: str = Field(description="The exact phrase from the answer that earned or lost these marks, or 'no supporting text'")
    note: str = Field(description="One sentence justifying the mark, referring to the quote")


class Evaluation(BaseModel):
    criteria: list[CriterionMark]


SYSTEM_V1 = "You are an experienced UPSC Civil Services Mains examiner."

SYSTEM_V2 = """You are an experienced UPSC Civil Services Mains examiner.

Mark the answer against the supplied rubric. Score each criterion separately,
never exceeding its stated maximum, in increments of 0.5."""

SYSTEM_V3 = """You are an experienced UPSC Civil Services Mains examiner.

Mark the answer against the supplied rubric. Score each criterion separately,
never exceeding its stated maximum, in increments of 0.5.

RULES YOU FOLLOW WITHOUT EXCEPTION:

1. MENTIONING A CONCEPT IS NOT USING IT. A criterion's marks are earned by
   deploying a concept to make a claim, draw a contrast, or support an
   argument. An answer that names the concept in a list, or asserts that it
   "is relevant" or "is important", has earned NOTHING for it. If you cannot
   point to the claim the answer makes WITH a concept, do not award for it.

2. QUOTE THE ANSWER. In every evaluation, quote the exact phrase that earned
   or lost the marks. A note you cannot support with a quotation from the
   answer is not a mark you can justify. Write "no supporting text" and award
   zero instead.

3. THE DIRECTIVE BINDS. "Critically examine", "Examine" and "Analyse" require
   the answer to state and engage a counter-position. A purely descriptive
   answer cannot exceed 60% of any criterion that depends on that engagement.

4. BAND ANCHORS. Before awarding, place the answer in a band:
     - 80-100%: delivers substantially everything the descriptor asks for
     - 55-79%:  delivers most of it, with an identifiable omission
     - 30-54%:  delivers some of it; significant parts absent or unsupported
     - 0-29%:   names the territory without delivering anything the descriptor asks"""

SYSTEMS = {"v1": SYSTEM_V1, "v2": SYSTEM_V2, "v3": SYSTEM_V3}


def build_user_message(q: Question, a: Answer, variant: str) -> str:
    head = (
        f"QUESTION ({q.directive}, word limit {q.word_limit}, {q.marks} marks):\n{q.text}\n\n"
    )
    if variant == "v1":
        return (
            head
            + f"ANSWER:\n{a.text}\n\n"
            + f"Score this answer out of {q.marks} marks. Return one entry with "
              f'criterion_id "overall" carrying the total.'
        )
    rubric = "\n".join(
        f"- id: {c.id}\n  criterion: {c.label} (maximum {c.weight} marks)\n"
        f"  what earns the marks: {c.descriptor}\n"
        f"  concepts an examiner expects: "
        f"{'; '.join(k.split('|')[0] for k in c.expected_concepts) or '(none listed)'}"
        for c in q.rubric
    )
    return (
        head
        + f"RUBRIC:\n{rubric}\n\n"
        + f"ANSWER ({len(a.text.split())} words):\n\"\"\"\n{a.text}\n\"\"\"\n\n"
        + "Mark this answer against each rubric criterion."
    )


def score_one(client: anthropic.Anthropic, q: Question, a: Answer, variant: str) -> dict:
    response = client.messages.parse(
        model=MODEL,
        max_tokens=16_000,
        # Marking a long-form answer against weighted criteria is exactly the
        # kind of task that benefits from reasoning before committing to a
        # number, so adaptive thinking stays on.
        thinking={"type": "adaptive"},
        output_config={"effort": "high"},
        output_format=Evaluation,
        system=SYSTEMS[variant],
        messages=[{"role": "user", "content": build_user_message(q, a, variant)}],
    )
    if response.stop_reason == "refusal":
        raise RuntimeError(f"{a.id}: refused ({response.stop_details})")
    parsed = response.parsed_output
    if parsed is None:
        raise RuntimeError(f"{a.id}: structured output failed to parse")

    maxima = {c.id: c.weight for c in q.rubric}
    if variant == "v1":
        total = min(float(q.marks), max(0.0, sum(c.awarded for c in parsed.criteria)))
        marks = {"overall": round(total * 2) / 2}
    else:
        # Clamp server-side: structured outputs guarantee a number, not that
        # the model respected the ceiling.
        marks = {
            c.criterion_id: max(0.0, min(maxima[c.criterion_id], round(c.awarded * 2) / 2))
            for c in parsed.criteria
            if c.criterion_id in maxima
        }
    return {
        "marks": marks,
        "notes": {c.criterion_id: {"quote": c.quote, "note": c.note} for c in parsed.criteria},
        "usage": {"input": response.usage.input_tokens, "output": response.usage.output_tokens},
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--prompt", choices=["v1", "v2", "v3"], required=True)
    ap.add_argument("--out", default=None)
    ap.add_argument("--repeats", type=int, default=1,
                    help="score each answer N times to measure run-to-run variance")
    ap.add_argument("--limit", type=int, default=None, help="score only the first N answers")
    ap.add_argument("--dry-run", action="store_true",
                    help="build and print the requests without calling the API")
    args = ap.parse_args()

    if args.dry_run:
        qs, answers = load_questions(), load_answers()[: args.limit or 1]
        for a in answers:
            q = qs[a.question_id]
            msg = build_user_message(q, a, args.prompt)
            print("=" * 72)
            print(f"{a.id}  ({args.prompt})  system = {len(SYSTEMS[args.prompt])} chars")
            print("=" * 72)
            print(msg[:1800] + ("\n  …[truncated]" if len(msg) > 1800 else ""))
            print()
        total_chars = sum(
            len(SYSTEMS[args.prompt]) + len(build_user_message(qs[a.question_id], a, args.prompt))
            for a in load_answers()
        )
        print(f"{len(load_answers())} answers, ~{total_chars // 4:,} input tokens for a full run "
              f"(~${total_chars / 4 / 1e6 * 4:.3f} input at Claude Opus 5.5 rates)")
        return 0

    try:
        client = anthropic.Anthropic()
    except Exception as err:
        print(f"could not construct a client: {err}", file=sys.stderr)
        print("Set ANTHROPIC_API_KEY, or run `ant auth login`.", file=sys.stderr)
        return 2

    qs = load_questions()
    answers = load_answers()[: args.limit]
    out: dict[str, list[dict]] = {}
    in_tok = out_tok = 0

    for i, a in enumerate(answers, 1):
        q = qs[a.question_id]
        runs = []
        for r in range(args.repeats):
            for attempt in range(4):
                try:
                    res = score_one(client, q, a, args.prompt)
                    runs.append(res)
                    in_tok += res["usage"]["input"]
                    out_tok += res["usage"]["output"]
                    break
                except anthropic.RateLimitError:
                    wait = 2 ** attempt
                    print(f"  rate limited, retrying in {wait}s", file=sys.stderr)
                    time.sleep(wait)
                except anthropic.APIConnectionError:
                    wait = 2 ** attempt
                    print(f"  connection error, retrying in {wait}s", file=sys.stderr)
                    time.sleep(wait)
                except anthropic.APIStatusError as err:
                    print(f"  {a.id}: upstream {err.status_code}", file=sys.stderr)
                    break
            else:
                print(f"  {a.id}: gave up after 4 attempts", file=sys.stderr)
        out[a.id] = runs
        totals = [sum(r["marks"].values()) for r in runs]
        spread = f"  spread {max(totals) - min(totals):.1f}" if len(totals) > 1 else ""
        print(f"[{i:2}/{len(answers)}] {a.id:22} {args.prompt}  "
              f"{totals[0] if totals else float('nan'):5.1f}/{q.total:.0f}{spread}")

    target = pathlib.Path(args.out or ROOT / "results" / f"api_scores_{args.prompt}.json")
    target.parent.mkdir(exist_ok=True)
    target.write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # Claude Opus 5.5: $4 per MTok input, $20 per MTok output.
    cost = in_tok / 1e6 * 4 + out_tok / 1e6 * 20
    print(f"\nwrote {target}")
    print(f"tokens: {in_tok:,} in / {out_tok:,} out   estimated cost ${cost:.3f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
