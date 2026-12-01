"""
Agreement analysis: how well does each engine recover the gold scores?

Metrics, and why each is here:

  MAE       mean absolute error in marks. The number a candidate feels.
  BIAS      mean SIGNED error. Separates "noisy" from "systematically generous".
            An engine with MAE 2.0 and bias +2.0 is not noisy, it is lenient,
            and those need different fixes.
  RMSE      penalises large errors. Diverges from MAE when an engine is usually
            close and occasionally catastrophic — which is the failure mode that
            destroys trust in an evaluation product.
  PEARSON   linear agreement on magnitude.
  SPEARMAN  rank agreement. An engine can have poor MAE and perfect ranking,
            which still supports "which of my answers was weakest".
  QWK       quadratic-weighted kappa over half-mark bands, the standard metric
            in the automated-essay-scoring literature. Corrects for the
            agreement you would get by chance.
  WITHIN-1  share of answers marked within one mark of gold. The practical bar.
"""

from __future__ import annotations

import json
import math
import pathlib
from statistics import mean

from corpus import BANDS, load_answers, load_questions, gold_scores, gold_total
import lexical

ROOT = pathlib.Path(__file__).resolve().parent.parent
RESULTS = ROOT / "results"


def pearson(xs, ys):
    n = len(xs)
    mx, my = mean(xs), mean(ys)
    num = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    dx = math.sqrt(sum((x - mx) ** 2 for x in xs))
    dy = math.sqrt(sum((y - my) ** 2 for y in ys))
    return num / (dx * dy) if dx and dy else float("nan")


def rank(vs):
    order = sorted(range(len(vs)), key=lambda i: vs[i])
    r = [0.0] * len(vs)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and vs[order[j + 1]] == vs[order[i]]:
            j += 1
        avg = (i + j) / 2 + 1
        for k in range(i, j + 1):
            r[order[k]] = avg
        i = j + 1
    return r


def spearman(xs, ys):
    return pearson(rank(xs), rank(ys))


def qwk(xs, ys, lo, hi, step=0.5):
    """Quadratic-weighted kappa over half-mark bins."""
    bins = [round(lo + i * step, 1) for i in range(int((hi - lo) / step) + 1)]
    idx = {b: i for i, b in enumerate(bins)}
    def b(v):
        return idx[min(bins, key=lambda c: abs(c - v))]
    n = len(bins)
    O = [[0] * n for _ in range(n)]
    for x, y in zip(xs, ys):
        O[b(x)][b(y)] += 1
    hx = [0] * n
    hy = [0] * n
    for x, y in zip(xs, ys):
        hx[b(x)] += 1
        hy[b(y)] += 1
    N = len(xs)
    E = [[hx[i] * hy[j] / N for j in range(n)] for i in range(n)]
    W = [[((i - j) ** 2) / ((n - 1) ** 2) for j in range(n)] for i in range(n)]
    num = sum(W[i][j] * O[i][j] for i in range(n) for j in range(n))
    den = sum(W[i][j] * E[i][j] for i in range(n) for j in range(n))
    return 1 - num / den if den else float("nan")


ENGINES = ["lexical", "v1", "v2", "v3"]

LABEL = {
    "gold": "gold (reference)", "lexical": "lexical (baseline)",
    "v1": "LLM v1 — naive", "v2": "LLM v2 — rubric", "v3": "LLM v3 — anchored",
}
SHORT = {
    "gold": "gold", "lexical": "lexical", "v1": "v1 naive",
    "v2": "v2 rubric", "v3": "v3 anchored",
}


def compute() -> dict:
    """Derive every published figure once.

    Both the markdown in results/ and the static page in page/ render from
    this, so a change to a metric cannot land in one and not the other.
    """
    qs = load_questions()
    answers = load_answers()
    llm = json.loads((ROOT / "data" / "llm_scores.json").read_text(encoding="utf-8"))

    rows = []
    for a in answers:
        q = qs[a.question_id]
        g = gold_total(q, a)
        lex = lexical.total(q, a)
        s = llm[a.id]
        rows.append({
            "answer": a.id, "question": q.id, "paper": q.paper, "band": a.band,
            "max": q.total, "gold": g,
            "lexical": lex,
            "v1": s["v1_total"],
            "v2": sum(s["v2"].values()),
            "v3": sum(s["v3"].values()),
            "gold_pct": 100 * g / q.total,
        })

    gold = [r["gold"] for r in rows]

    def stats(name):
        pred = [r[name] for r in rows]
        err = [p - g for p, g in zip(pred, gold)]
        # Normalise to a common 0-15 scale so the 10- and 15-mark questions
        # are comparable for kappa.
        gn = [15 * r["gold"] / r["max"] for r in rows]
        pn = [15 * r[name] / r["max"] for r in rows]
        return {
            "engine": name,
            "mae": mean(abs(e) for e in err),
            "bias": mean(err),
            "rmse": math.sqrt(mean(e * e for e in err)),
            "pearson": pearson(gold, pred),
            "spearman": spearman(gold, pred),
            "qwk": qwk(gn, pn, 0, 15),
            "within1": 100 * sum(1 for e in err if abs(e) <= 1.0) / len(err),
            "within2": 100 * sum(1 for e in err if abs(e) <= 2.0) / len(err),
        }

    overall = [stats(e) for e in ENGINES]

    band_bias = []
    for band in BANDS:
        sub = [r for r in rows if r["band"] == band]
        band_bias.append({
            "band": band,
            "gold_pct": mean(r["gold_pct"] for r in sub),
            **{e: mean(r[e] - r["gold"] for r in sub) for e in ENGINES},
        })

    separation = []
    for e in ["gold"] + ENGINES:
        a_ = mean(100 * r[e] / r["max"] for r in rows if r["band"] == "A_strong")
        d_ = mean(100 * r[e] / r["max"] for r in rows if r["band"] == "D_keyword_stuffed")
        fails = sum(1 for qid in {r["question"] for r in rows}
                    if next(r[e] for r in rows if r["question"] == qid and r["band"] == "D_keyword_stuffed")
                    >= next(r[e] for r in rows if r["question"] == qid and r["band"] == "C_unstructured"))
        separation.append({"engine": e, "a": a_, "d": d_, "sep": a_ - d_,
                           "fails": fails, "n_questions": len(qs)})

    return {"rows": rows, "overall": overall, "band_bias": band_bias,
            "separation": separation, "n_answers": len(rows), "n_questions": len(qs)}


def main() -> None:
    c = compute()
    rows, overall, engines = c["rows"], c["overall"], ENGINES

    RESULTS.mkdir(exist_ok=True)

    def md_table(headers, body):
        out = ["| " + " | ".join(headers) + " |", "|" + "|".join("---" for _ in headers) + "|"]
        out += ["| " + " | ".join(body_row) + " |" for body_row in body]
        return "\n".join(out)

    # ---- overall agreement
    body = [[
        LABEL[s["engine"]],
        f'{s["mae"]:.2f}', f'{s["bias"]:+.2f}', f'{s["rmse"]:.2f}',
        f'{s["pearson"]:.3f}', f'{s["spearman"]:.3f}', f'{s["qwk"]:.3f}',
        f'{s["within1"]:.0f}%', f'{s["within2"]:.0f}%',
    ] for s in overall]
    agreement = md_table(
        ["Engine", "MAE", "Bias", "RMSE", "Pearson r", "Spearman ρ", "QWK", "Within 1", "Within 2"], body)

    # ---- per-band bias: where does each engine go wrong?
    band_rows = [
        [b["band"], f'{b["gold_pct"]:.0f}%'] + [f'{b[e]:+.2f}' for e in engines]
        for b in c["band_bias"]
    ]
    per_band = md_table(["Band", "Mean gold", "lexical", "v1 naive", "v2 rubric", "v3 anchored"], band_rows)

    # ---- the discriminating test: does the engine separate A from D?
    sep_rows = [
        [f'**{SHORT[s_["engine"]]} (reference)**' if s_["engine"] == "gold" else SHORT[s_["engine"]],
         f'{s_["a"]:.0f}%', f'{s_["d"]:.0f}%', f'{s_["sep"]:+.0f}pp',
         f'{s_["fails"]}/{s_["n_questions"]}']
        for s_ in c["separation"]
    ]
    separation = md_table(
        ["Engine", "Band A (strong)", "Band D (keyword-stuffed)", "Separation",
         "Questions where D ≥ C"], sep_rows)

    # ---- full per-answer table
    detail = md_table(
        ["Answer", "Band", "Max", "Gold", "lexical", "v1", "v2", "v3"],
        [[r["answer"], r["band"], f'{r["max"]:.0f}', f'{r["gold"]:.1f}',
          f'{r["lexical"]:.1f}', f'{r["v1"]:.1f}', f'{r["v2"]:.1f}', f'{r["v3"]:.1f}']
         for r in rows])

    (RESULTS / "agreement.md").write_text(f"""# Agreement with gold

<!-- GENERATED by harness/analyse.py — do not edit by hand. -->

Gold scores are derived from each answer's construction spec, not rated after
the fact. See [`docs/methodology.md`](../docs/methodology.md).

n = {c["n_answers"]} answers across {c["n_questions"]} questions.

## Overall

{agreement}

Bias is the mean **signed** error, in marks. A positive bias means the engine
is systematically generous. MAE and bias together distinguish an engine that is
noisy from one that is simply lenient — they need different fixes.

## Where each engine goes wrong, by band

Mean signed error in marks. Positive = too generous.

{per_band}

## The discriminating test

Band D answers name every expected concept and make no argument. Band C answers
are substantively good and badly organised. Any scorer whose output is driven
by concept presence will rank D above C. An examiner ranks C far above D.

{separation}

## Per-answer detail

{detail}
""", encoding="utf-8")

    # ---- machine-readable
    (RESULTS / "scores.csv").write_text(
        "answer,question,paper,band,max,gold,lexical,v1,v2,v3\n" +
        "\n".join(f'{r["answer"]},{r["question"]},{r["paper"]},{r["band"]},{r["max"]:.0f},'
                  f'{r["gold"]:.1f},{r["lexical"]:.1f},{r["v1"]:.1f},{r["v2"]:.1f},{r["v3"]:.1f}'
                  for r in rows) + "\n", encoding="utf-8")

    # ---- console
    print(f"{'engine':20} {'MAE':>6} {'bias':>7} {'RMSE':>6} {'r':>7} {'rho':>7} {'QWK':>7} {'±1':>6}")
    print("-" * 72)
    for s in overall:
        print(f'{s["engine"]:20} {s["mae"]:6.2f} {s["bias"]:+7.2f} {s["rmse"]:6.2f} '
              f'{s["pearson"]:7.3f} {s["spearman"]:7.3f} {s["qwk"]:7.3f} {s["within1"]:5.0f}%')
    print()
    print(f"{'band':24} {'gold':>6} " + " ".join(f"{e:>10}" for e in engines))
    print("-" * 72)
    for b in c["band_bias"]:
        print(f'{b["band"]:24} {b["gold_pct"]:5.0f}% ' +
              " ".join(f'{b[e]:+10.2f}' for e in engines))
    print(f"\nwrote {RESULTS/'agreement.md'} and {RESULTS/'scores.csv'}")


if __name__ == "__main__":
    main()
