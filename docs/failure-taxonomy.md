# Failure taxonomy

Each failure below is named, defined so it can be tested for, illustrated from
the corpus, and paired with the mitigation that measurably fixed it.

---

## F1 — Concept-presence inflation

**The scorer awards marks for a concept appearing, rather than for the concept
being used to make a claim.**

The dominant failure of every engine except the anchored prompt, and the single
largest source of error in the study.

> **Observed:** `m.gs2.001__D` — gold 4.0 / 15. Lexical 10.0. Naive 10.0.
> Rubric-supplied 7.5. Anchored 2.5.
>
> The answer reads: *"There are several institutional mechanisms. The Finance
> Commission is relevant here, and so is Article 280. Tax devolution and
> grants-in-aid are also important, along with Article 275."*
>
> Every concept the rubric names is present. Nothing is claimed about any of
> them.

**How to test for it.** Build an answer that names every expected concept
inside a sentence of the form *"X is relevant"*. If the scorer rates it above
the 30th percentile, it has this failure.

**Mitigation, measured.** The explicit rule — *a criterion's marks are earned
by deploying a concept to make a claim; an answer that asserts it "is relevant"
has earned nothing* — moves band D bias from **+2.81 to −1.19 marks**.

**Why it is dangerous rather than merely wrong.** Learners optimise against the
scorer they are given. This one teaches that listing terminology earns marks,
in an exam where it does not.

---

## F2 — Fluency substitution

**With no criteria to check against, the scorer substitutes the only signals
available: fluency, paragraphing, vocabulary and apparent confidence.**

> **Observed:** `m.gs3.001__B` — gold 10.0 / 15, naive prompt 12.0.
>
> The answer is fluent, well-paragraphed and detailed on five tensions. It is
> also missing the entire equity-and-international criterion — no CBDR, no
> climate finance, no CBAM. The naive prompt does not notice, because it has
> nothing to notice the absence *with*.

**Direction.** Generous, by +2.06 marks on band B.

**Mitigation, measured.** Supplying the rubric: +2.06 → +0.31.

---

## F3 — Presentation penalty

**The mirror of F2. A substantively strong answer that is badly organised is
penalised far beyond what the structure criterion is worth.**

> **Observed:** `m.gs4.001__C` — gold 11.0 / 15, naive prompt 7.0.
>
> The answer is an unparagraphed stream, and it contains a concrete, sequenced,
> lawful course of action: *"tell the SDLC to finish the verification fast and
> also call the gram sabhas because their consent is needed under the law."*
> That is the criterion worth 5 marks, delivered.

**Direction.** Harsh, by −3.06 marks on band C.

**Why it compounds with F2.** F2 and F3 point in opposite directions, so they
do not cancel — they create a **5.1-mark swing** between two answers of similar
substance, driven entirely by formatting. A scorer with both is not noisy; it
is measuring the wrong variable.

**Mitigation, measured.** Supplying the rubric: −3.06 → −0.25.

---

## F4 — Central tendency

**Everything lands in the middle. The scorer avoids the top and bottom bands,
so the marks compress and stop discriminating.**

Visible in the rubric-only prompt as the gap between MAE (0.81) and RMSE
(1.40): usually close, occasionally badly wrong, and wrong in the direction of
the middle.

**Mitigation, measured.** Explicit band anchors with percentage ranges and a
description of what each band delivers. RMSE **1.40 → 0.79**.

---

## F5 — Imputed content

**The scorer awards marks for what a competent candidate would plausibly have
meant, rather than for what is on the page.**

Hardest to observe directly, because it hides inside otherwise reasonable
marks. It surfaces when a scorer is required to quote its evidence and cannot.

> **Observed:** `m.gs4.001__B` — the action criterion, worth 5 marks.
> Rubric-only awards 1.0; anchored awards 0.0.
>
> The answer says the administrator *"must find an appropriate middle path that
> respects the law while also recognising practical realities."* A reader
> supplies the intent. There is no step, no statute and no sequence to quote.

**Mitigation, measured.** Requiring a verbatim quotation for every mark, with
*"no supporting text"* and a zero as the alternative. This is also the rule
that makes the feedback usable: a learner can act on a quotation from their own
answer and cannot act on a paraphrase of it.

---

## F6 — Over-correction

**The failure introduced by fixing the others.**

The anchored prompt runs at **−0.56 marks of bias overall** and **−1.19 on band
D**. Having been told that mention is not use, it becomes reluctant to credit
genuine but brief use.

> **Observed:** `m.gs2.001__E` — gold 3.0, anchored 2.0. The answer does grasp
> that the Centre collects and the States spend, which is real framing credit;
> the anchored prompt gives it 1.0 of 4.

**Why it is being accepted rather than fixed.** For a learning product this is
the right direction to err: a learner told their answer is weaker than it is
writes another one. A learner told an empty answer is adequate stops improving.

**It is still a bias**, it is reported rather than rounded away, and it is the
next thing to tune — the handle is softening rule 4's lowest band from "names
the territory without delivering anything" to something that credits partial
delivery.

---

## Summary

| Failure | Direction | Worst-affected band | Mitigation | Measured effect |
|---|---|---|---|---|
| F1 Concept-presence inflation | generous | D | "Mentioning is not using" | +2.81 → −1.19 |
| F2 Fluency substitution | generous | B | Supply the rubric | +2.06 → +0.31 |
| F3 Presentation penalty | harsh | C | Supply the rubric | −3.06 → −0.25 |
| F4 Central tendency | compressive | all | Band anchors | RMSE 1.40 → 0.79 |
| F5 Imputed content | generous | B | Require a quotation | action criterion 1.0 → 0.0 |
| F6 Over-correction | harsh | D, E | *accepted, not fixed* | bias −0.56 |
