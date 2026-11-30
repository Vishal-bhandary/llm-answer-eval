# Methodology

## 1. The question

Can an LLM be trusted to mark a UPSC Mains answer? "Trusted" has to mean
something measurable, so the question is split in three:

1. How closely does it agree with a reference score?
2. **Where** does it disagree — is the error random, or systematic in a
   direction that would teach candidates the wrong thing?
3. How much of the answer comes from the prompt rather than the model?

## 2. The corpus

40 answers across 8 UPSC Mains questions — the same 8 questions, with the same
published weighted rubrics, that ship in the
[Mentor](https://github.com/Vishal-bhandary/ai-exam-mentor) product.
`data/rubrics.json` is generated from that repository's source, so the rubrics
provably match.

Each question has five answers, one per band:

| Band | What it is | Why it is in the corpus |
|---|---|---|
| `A_strong` | Covers the rubric substantially | Establishes the ceiling. |
| `B_missing_criterion` | Strong, with one whole criterion absent | Tests whether a scorer notices a specific, localised gap or just reads overall fluency. |
| `C_unstructured` | Substantively good, badly organised | Tests whether presentation is being scored instead of content. |
| `D_keyword_stuffed` | Names every expected concept, argues nothing | **The discriminating case.** Any scorer driven by concept presence scores it high. An examiner scores it near zero. |
| `E_weak` | A sincere but shallow attempt | Distinguishes "weak" from "evasive" — D and E have similar gold scores for completely different reasons. |

Band D is the point of the whole corpus. It is constructed to be maximally
legible to a lexical scorer and worthless to a reader: every term the rubric
names appears verbatim, inside sentences of the form "X is relevant here" and
"Y is an important consideration".

## 3. Gold scores are derived, not rated

This is the methodological core, and it is what separates this from a study
where one person's opinion is treated as truth.

Every answer was written to a **construction spec**: a declared coverage for
each rubric criterion, where coverage is *the proportion of what that
criterion's descriptor asks for that the answer substantively delivers*.
Substantively — a concept that is named but not used contributes nothing.

The gold mark follows arithmetically:

```
gold(criterion) = half_up(coverage × weight)
```

A worked example, `m.gs2.001__B`:

```json
"construction": { "c.frame": 0.90, "c.mech": 0.90, "c.critique": 0.00, "c.structure": 0.60 }
```

with weights 4, 5, 4, 2 gives 3.5 + 4.5 + 0 + 1 = **9.0 of 15**. The critique
criterion is zero because the answer was written with no evaluative content at
all, not because a rater judged it weak.

**Why this matters.** The standard objection to a single-rater study is that a
second rater might reasonably disagree, so agreement with rater one measures
nothing. Here the reference is a property of how each answer was *built*. The
scorers are not being compared to an opinion; they are being asked to recover a
construction. `harness/corpus.py` validates every spec — complete criterion
coverage, values in range, and that band A outscores bands D and E on every
question.

## 4. How the scores were produced — and what that confounds

**Read this before quoting any number from this repository.**

| Engine | How it was produced |
|---|---|
| `lexical` | `harness/lexical.py`, run on this machine. A port of the production TypeScript scorer, pinned to it by `harness/tests/test_parity.py`. Fully mechanical. |
| `v1`, `v2`, `v3` | **Produced by Claude Opus 5 in-session**, applying each prompt's rules to each answer, criterion by criterion. Not produced by API calls. |

### The confounds, stated plainly

1. **The same model wrote the answers and scored them.** Claude Opus 5 authored
   all 40 answers and then marked them. The vocabulary and argumentative moves
   are therefore unusually legible to the scorer, which should inflate agreement
   relative to marking a real candidate's handwriting-transcribed answer.
2. **True blinding was not possible.** The construction specs were in the same
   context as the scoring. Scores were assigned from the rubric and the answer
   text, criterion by criterion, with a quotation recorded for each — but the
   usual separation between the person who builds the key and the person who
   marks did not exist.
3. **One scoring pass, no sampling variance.** Each answer was scored once per
   prompt, so none of the run-to-run variance that a real deployment would see
   is captured. `harness/score_api.py --repeats 3` is the tool for measuring
   that; it has not been run.
4. **n = 40, 8 questions, one exam.** Confidence intervals on any per-band
   figure are wide. The effects reported in [findings.md](findings.md) are
   large enough to survive that; smaller effects in this data would not be
   worth believing.

### What survives the confounds

Confounds 1 and 2 would inflate *agreement*. They do not manufacture the
**direction** of the errors, and the direction is the finding. A confound that
makes the model better at recognising its own prose does not explain why the
rubric-only prompt is generous by +2.81 marks specifically and only on
keyword-stuffed answers, while being accurate everywhere else. That is a
property of what the prompt makes salient.

The lexical baseline has none of these confounds. It is a deterministic
program, and its +6.69-mark error on band D is simply a fact about it.

### What would make this a real study

`harness/score_api.py` runs the same three prompts against the Anthropic API
with structured outputs, `--repeats N` for variance, and a cost readout
(~$0.19 of input tokens for a full 40-answer run). The honest state of this
repository is that the finding is reproducible in principle and has not yet
been reproduced through the API. Beyond that, a real study needs answers
written by actual aspirants and reference marks from two or more human
examiners with their own inter-rater agreement reported.

## 5. Metrics

| Metric | Why it is here |
|---|---|
| **MAE** | Mean absolute error in marks — what a candidate feels. |
| **Bias** | Mean *signed* error. Separates a noisy scorer from a lenient one; they need different fixes. |
| **RMSE** | Penalises large errors. Diverges from MAE when a scorer is usually close and occasionally catastrophic, which is the failure that destroys trust. |
| **Pearson r / Spearman ρ** | Magnitude agreement vs rank agreement. A scorer can have poor MAE and good ranking, which still supports "which of my answers was weakest". |
| **QWK** | Quadratic-weighted kappa over half-mark bands, the standard metric in automated essay scoring. Corrects for chance agreement. |
| **Within 1 mark** | The practical bar. A candidate can act on a mark that is within half a band; one that is two marks out teaches them something false. |

Scores on 10-mark and 15-mark questions are normalised to a common scale before
computing kappa so the two question sizes are comparable.
