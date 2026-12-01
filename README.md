# llm-answer-eval

**How far can an LLM be trusted to mark a UPSC Mains answer — and exactly where
does it go wrong?**

40 answers, 8 questions, 4 scoring engines, reference scores derived from
construction rather than rated. Built for the
[Mentor](https://github.com/Vishal-bhandary/ai-exam-mentor) product, whose
flagship feature is rubric-based answer evaluation and whose central risk is
that the evaluation is wrong in a way nobody notices.

**[Read the results →](https://vishal-bhandary.github.io/llm-answer-eval/)**
Charts, every figure, and what follows for the product.

![The results page](docs/screenshots/page-top.png)

**→ [Findings](docs/findings.md) · [Methodology](docs/methodology.md) ·
[Failure taxonomy](docs/failure-taxonomy.md)**

---

## The headline

| Engine | MAE | Bias | QWK | Within 1 mark |
|---|---|---|---|---|
| lexical baseline (the product's offline scorer) | 2.26 | +1.09 | 0.447 | 45% |
| **LLM — naive prompt** | **2.54** | **+1.21** | **0.462** | **25%** |
| LLM — rubric supplied | 0.81 | +0.56 | 0.899 | 80% |
| LLM — rubric + anchors | **0.59** | −0.56 | **0.971** | **88%** |

**An LLM with a bad prompt is worse than 200 lines of string matching.** Higher
mean absolute error than the deterministic scorer, within a mark on a quarter
of answers against its 45% — and more expensive.

**Most of the distance from unusable to usable is bought by the prompt, not the
model.** Same model, same answers, same rubric: MAE falls 2.54 → 0.59, a 77%
reduction, entirely from what the prompt makes salient.

---

## The test that matters

The corpus contains, for every question, a **keyword-stuffed** answer that
names every concept the rubric expects and argues nothing — sentences of the
form *"The Finance Commission is relevant here, and so is Article 280."* — and
an **unstructured** answer that is substantively good and badly organised.

An examiner ranks the unstructured answer far above the stuffed one. A scorer
driven by concept presence does the opposite.

| Engine | Band A (strong) | Band D (stuffed) | Separation | **Questions where stuffed ≥ good** |
|---|---|---|---|---|
| gold (reference) | 89% | 24% | +65pp | **0 / 8** |
| lexical | 82% | 76% | **+6pp** | **4 / 8** |
| LLM naive | 88% | 65% | +22pp | **8 / 8** |
| LLM rubric | 86% | 45% | +42pp | 0 / 8 |
| LLM anchored | 86% | 15% | +72pp | 0 / 8 |

The naive prompt ranks the empty answer above the good one **on every question
in the corpus**. The lexical scorer separates the best answers from the
emptiest by six percentage points, which is to say not at all.

**Why this is the finding that matters for a product, not just for a model.** A
learner optimises against the scorer they are given. One with this bias does
not merely mis-mark — it teaches candidates that listing terminology earns
marks, in an exam where the real examiner rewards the opposite. That is worse
than giving no feedback.

---

## Gold scores are derived, not rated

The usual objection to a single-rater study is that a second rater might
reasonably disagree, so agreement with rater one measures nothing.

Every answer here was written to a **construction spec**: a declared coverage
per rubric criterion, where coverage means the proportion of what that
criterion asks for that the answer *substantively delivers*. The gold mark is
`half_up(coverage × weight)`.

```json
"construction": { "c.frame": 0.90, "c.mech": 0.90, "c.critique": 0.00, "c.structure": 0.60 }
```

Weights 4, 5, 4, 2 → **9.0 of 15**. The critique criterion is zero because the
answer was *built* with no evaluative content, not because a rater judged it
weak. The scorers are not being compared to an opinion; they are being asked to
recover a construction.

---

## Read this before quoting a number

The LLM scores were **produced by Claude Opus 5 in-session, not through the
API**, and the same model wrote the answers it then marked.
[methodology.md §4](docs/methodology.md#4-how-the-scores-were-produced--and-what-that-confounds)
sets out all four confounds and what survives them: the confounds would inflate
*agreement*, and the finding is the **direction** of the errors. A model being
good at recognising its own prose does not explain why the rubric-only prompt
is generous by +2.81 marks specifically and only on keyword-stuffed answers.

The lexical baseline has none of these confounds. It is a deterministic
program, and its +6.69-mark error on band D is simply a fact about it.

`harness/score_api.py` runs the identical prompts against the real Anthropic
API with structured outputs and `--repeats N` for run-to-run variance. It has
not been run against a key. ~$0.19 of input tokens for a full 40-answer pass.

---

## What is in here

```
docs/
├── findings.md          the results — start here
├── methodology.md       corpus design, gold derivation, confounds
└── failure-taxonomy.md  six named failure modes, each with a mitigation and its measured effect
data/
├── rubrics.json         generated from the product repo, so the rubrics provably match
├── answers/*.json       40 answers, each with its construction spec and the reasoning for it
└── llm_scores.json      v1/v2/v3 scores with per-criterion notes
prompts/
├── v1_naive.md          the prompt everyone writes first
├── v2_rubric.md         rubric supplied
└── v3_anchored.md       + mention-is-not-use, quote-the-answer, directive, band anchors
harness/
├── corpus.py            loading, gold derivation, validation
├── lexical.py           port of the product's offline scorer — the baseline
├── analyse.py           MAE, bias, RMSE, Pearson, Spearman, QWK, per-band
├── score_api.py         runnable against the real API
└── tests/test_parity.py pins the port to the TypeScript original
results/
├── agreement.md         generated
└── scores.csv           generated
```

## Run it

```bash
pip install -r harness/requirements.txt
```

```bash
make
```

Against the real API:

```bash
export ANTHROPIC_API_KEY=sk-ant-...
```

```bash
python harness/score_api.py --prompt v3 --repeats 3
```

---

## Two bugs this repository's own tests caught

Both would have silently invalidated published numbers, and neither was found
by inspection.

**Python's `round()` is not JavaScript's `Math.round()`.** Python uses
banker's rounding, so `round(8.5)` is `8`; JavaScript rounds half up, so
`Math.round(8.5)` is `9`. The lexical scorer ships in TypeScript and was ported
to Python here. That one-line difference changed **12 of 145 criterion
scores** — every criterion where the 85% content ceiling lands on exactly 4.25
marks. Caught by `tests/test_parity.py`, which scores this corpus with the
production TypeScript scorer and compares.

**A rubric keyword can be harvested from the question itself.** An early
version of the product's lexical scorer gave a band D answer 45% on one
question because the answer restated the question, and the question text
contains the rubric's own keywords. Fixed upstream by stripping sentences whose
significant tokens are ≥70% contained in the question before scoring concepts.

---

## The sibling repositories

| Repo | What it is |
|---|---|
| [ai-exam-mentor](https://github.com/Vishal-bhandary/ai-exam-mentor) · [**live app →**](https://vishal-bhandary.github.io/ai-exam-mentor/) | The product. Its Mains evaluation screen links here, and the 85% content ceiling on its offline engine is a direct consequence of Finding 1. |
| [mentor-analytics](https://github.com/Vishal-bhandary/mentor-analytics) · [**dashboard →**](https://vishal-bhandary.github.io/mentor-analytics/) | Funnel, retention and experiment teardown of that product. |

---

Built by [Vishal Bhandary](https://github.com/Vishal-bhandary).
