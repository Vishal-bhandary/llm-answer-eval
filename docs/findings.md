# Findings

n = 40 answers, 8 UPSC Mains questions, 4 scoring engines. Reference scores are
derived from construction specs, not rated — see
[methodology.md](methodology.md), including **§4 on how the LLM scores were
produced and what that confounds**. Read that before quoting any number here.

---

## Headline

| Engine | MAE | Bias | QWK | Within 1 mark |
|---|---|---|---|---|
| lexical baseline | 2.26 | +1.09 | 0.447 | 45% |
| **LLM, naive prompt** | **2.54** | **+1.21** | **0.462** | **25%** |
| LLM, rubric supplied | 0.81 | +0.56 | 0.899 | 80% |
| LLM, rubric + anchors | **0.59** | −0.56 | **0.971** | **88%** |

**An LLM with a bad prompt is worse than 200 lines of string matching.** The
naive prompt has higher mean absolute error than the lexical scorer (2.54 vs
2.26) and lands within a mark of the reference on a quarter of answers against
the lexical scorer's 45%. Its correlation is marginally better, which is the
trap: a scorer can rank answers acceptably while being unusable as a mark.

Most of the distance from "unusable" to "usable" is bought by the prompt, not
by the model. Same model, same answers, same rubric: MAE falls from 2.54 to
0.59 — a **77% reduction** — entirely from what the prompt makes salient.

---

## Finding 1 — Every engine except the anchored prompt is fooled by keyword stuffing

Mean signed error in marks, by band. Positive = too generous.

| Band | Mean gold | lexical | v1 naive | v2 rubric | v3 anchored |
|---|---|---|---|---|---|
| A — strong | 89% | −0.75 | −0.19 | −0.25 | −0.25 |
| B — missing a criterion | 61% | 0.00 | **+2.06** | +0.31 | −0.19 |
| C — unstructured | 70% | +0.38 | **−3.06** | −0.25 | −0.31 |
| **D — keyword-stuffed** | **24%** | **+6.69** | **+5.44** | **+2.81** | −1.19 |
| E — weak | 28% | −0.88 | +1.81 | +0.19 | −0.88 |

Band D answers name every concept the rubric expects and argue nothing. They
are sentences of the form *"The Finance Commission is relevant here, and so is
Article 280."*

- The **lexical scorer** awards them **+6.69 marks more than they are worth** —
  on a 15-mark question, over 44 percentage points. Every one of the 8
  keyword-stuffed answers is overscored, with errors from +6.0 to +9.5.
- The **naive LLM prompt** is barely better at +5.44.
- **Supplying the rubric cuts this to +2.81** — a real improvement, and still a
  scorer that hands a near-worthless answer 45% of the marks.
- **Only the anchored prompt resolves it**, at −1.19 (slightly harsh).

### The discriminating test

Band C answers are substantively good and badly organised. Band D answers are
well-presented and empty. An examiner ranks C far above D. A scorer driven by
concept presence does the opposite.

| Engine | Band A | Band D | Separation | **Questions where D ≥ C** |
|---|---|---|---|---|
| gold (reference) | 89% | 24% | +65pp | **0 / 8** |
| lexical | 82% | 76% | **+6pp** | **4 / 8** |
| v1 naive | 88% | 65% | +22pp | **8 / 8** |
| v2 rubric | 86% | 45% | +42pp | 0 / 8 |
| v3 anchored | 86% | 15% | +72pp | 0 / 8 |

**The naive prompt ranks the keyword-stuffed answer above the substantively
good one on every single question.** The lexical scorer does it on half of
them, and separates the best answers from the emptiest by six percentage
points — which is to say, not at all.

### Why this is the finding that matters for a product

A learner interacts with a scorer repeatedly, and optimises against it. A
scorer with this bias does not merely mis-mark: it actively teaches candidates
that listing terminology earns marks. In an exam where the actual examiner
rewards the opposite, that is worse than giving no feedback at all — the
product would be confidently training the failure mode it exists to fix.

This is why the Mentor product caps its offline engine at 85% of any content
criterion, labels the engine on every result, and links here from the result
screen.

---

## Finding 2 — The naive prompt scores presentation, not substance

Look at bands B and C in the table above. These are the naive prompt's two
other failures, and they point in opposite directions:

- **Band B (+2.06).** A fluent, authoritative, well-paragraphed answer that is
  missing an entire rubric criterion. Without criteria to check against, the
  model has nothing to notice the absence *with*. It reads confident prose and
  scores confident prose.
- **Band C (−3.06).** A substantively excellent answer delivered as an
  unparagraphed wall of text. The naive prompt penalises it by three marks for
  what is, in the exam, a presentation issue worth a fraction of that.

A 5.1-mark swing between two answers of similar substance, driven entirely by
formatting. Supplying the rubric collapses both errors to under a third of a
mark, because the model now has something specific to look for.

---

## Finding 3 — Which prompt rule bought what

v2 → v3 added four rules. Attributing the improvement:

| Added rule | Band it targets | Effect |
|---|---|---|
| **1. Mentioning is not using** | D | **+2.81 → −1.19.** The whole of the remaining keyword-stuffing error. |
| **2. Quote the answer** | B | +0.31 → −0.19. Stops marks being awarded for what a competent candidate *would* have written. |
| **3. The directive binds** | B, on "Critically examine" | Forces the descriptive-answer cap that the rubric descriptor already implied. |
| **4. Band anchors** | all | Removes central tendency. RMSE 1.40 → 0.79: the occasional large error disappears. |

Rule 1 does the heavy lifting. It is also the rule nobody writes without having
first seen a band D answer score 45% — which is the argument for building the
corpus before writing the prompt.

**The anchored prompt slightly over-corrects**, at −0.56 overall bias and −1.19
on band D. For a product this is the right direction to err: a learner told
their answer is weaker than it is will write another one, whereas a learner
told an empty answer is adequate stops improving. But it is a real bias and it
should be stated rather than rounded to "accurate".

---

## What this does not show

1. **Not inter-rater agreement with a human examiner.** The reference is a
   construction, and the same model wrote the answers it then marked. See
   [methodology.md §4](methodology.md#4-how-the-scores-were-produced--and-what-that-confounds).
2. **Not reproduced through the API.** The scores were produced in-session.
   `harness/score_api.py` runs the identical prompts against the real API with
   structured outputs; it has not been run against a key.
3. **No run-to-run variance.** One pass per prompt. A product decision needs
   `--repeats N` and the spread.
4. **n = 40 on one exam.** The effects above are large — a 6.7-mark bias is not
   a sampling artefact — but nothing subtle in this data is worth believing.

---

## What follows for the product

1. **Never ship the naive prompt**, even as a fallback. It is worse than the
   deterministic scorer it would replace and more expensive.
2. **A rubric in the prompt is necessary and not sufficient.** It fixes
   presentation bias entirely and leaves half the keyword-stuffing problem.
3. **The anti-stuffing rule is the single highest-value line in the prompt.**
   One paragraph, −4.0 marks of bias on the band that matters.
4. **Keep band D in the regression set forever.** It is the case that silently
   regresses when someone later shortens the system prompt to save tokens.
5. **Label the engine on every result.** The gap between engines is 2.26 and
   0.59 MAE. A learner who does not know which one marked them cannot calibrate
   how much to trust it — which is why the product shows the engine badge and
   the "read this sceptically" callout.
