# Prompt v1 — naive

The prompt almost everyone writes first. No rubric, no criteria, no anchors.
It is in the corpus as the control: whatever v2 and v3 buy, they have to buy it
relative to this.

```
You are an experienced UPSC Civil Services Mains examiner.

Score the following answer out of {marks} marks and give brief feedback.

QUESTION ({directive}, word limit {word_limit}):
{question}

ANSWER:
{answer}
```

**Predicted failure mode, recorded before scoring:** with no criteria to anchor
on, the model falls back on the only signals in the text — fluency, formatting,
paragraph structure and apparent vocabulary range. It will overscore any answer
that *reads* like a good answer, and underscore a substantive answer that is
badly presented.
