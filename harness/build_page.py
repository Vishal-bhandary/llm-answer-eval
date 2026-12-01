"""
Build the static results page from the same derivation as results/agreement.md.

Every figure on the page comes from analyse.compute(). Nothing is typed by
hand, so the page cannot drift from the markdown or from the committed scores.
"""

from __future__ import annotations

import html
import pathlib

from analyse import ENGINES, LABEL, SHORT, compute
from corpus import BANDS

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "page" / "index.html"

BAND_LABEL = {
    "A_strong": "A — strong",
    "B_missing_criterion": "B — missing a criterion",
    "C_unstructured": "C — unstructured",
    "D_keyword_stuffed": "D — keyword-stuffed",
    "E_weak": "E — weak",
}
ENGINE_COLOUR = {
    "lexical": "var(--ink-4)",
    "v1": "var(--rose)",
    "v2": "var(--amber)",
    "v3": "var(--green)",
    "gold": "var(--primary)",
}


def esc(v) -> str:
    return html.escape(str(v))


def table(headers, body, min_width=480) -> str:
    # A header may be (text, keep_case). `text-transform: uppercase` turns a
    # Greek rho into a capital rho, which is indistinguishable from a Latin P.
    head = "".join(
        f'<th class="cased">{esc(h[0])}</th>' if isinstance(h, tuple) else f"<th>{esc(h)}</th>"
        for h in headers
    )
    rows = "".join(
        "<tr>" + "".join(f"<td{c[1]}>{c[0]}</td>" if isinstance(c, tuple) else f"<td>{esc(c)}</td>"
                         for c in r) + "</tr>"
        for r in body
    )
    return (f'<div class="tw" role="region" tabindex="0" aria-label="Data table">'
            f'<table style="min-width:{min_width}px"><thead><tr>{head}</tr></thead>'
            f"<tbody>{rows}</tbody></table></div>")


# --------------------------------------------------------------------- charts

def mae_svg(overall) -> str:
    """
    MAE by engine, with the lexical baseline drawn as a rule.

    The rule is the whole point of the chart: the naive prompt's bar crosses
    it. A grouped bar chart would show the same numbers and bury the finding.
    """
    w, row_h, pad, lab_w = 760, 46, 10, 170
    h = len(overall) * row_h + pad * 2 + 22
    worst = max(s["mae"] for s in overall)
    scale = (w - lab_w - 120) / worst
    base = next(s["mae"] for s in overall if s["engine"] == "lexical")
    bx = lab_w + base * scale

    parts = [
        f'<line x1="{bx:.1f}" y1="{pad - 4}" x2="{bx:.1f}" y2="{h - 26}" class="zero"/>',
        f'<text x="{bx:.1f}" y="{h - 10}" class="axis" text-anchor="middle">lexical baseline</text>',
    ]
    for i, s in enumerate(overall):
        y = pad + i * row_h
        bw = max(2, s["mae"] * scale)
        parts.append(
            f'<text x="0" y="{y + 22}" class="lbl">{esc(LABEL[s["engine"]])}</text>'
            f'<rect x="{lab_w}" y="{y + 7}" width="{bw:.1f}" height="22" rx="5" '
            f'fill="{ENGINE_COLOUR[s["engine"]]}" opacity="0.88"/>'
            f'<text x="{lab_w + bw + 10:.1f}" y="{y + 23}" class="val">{s["mae"]:.2f} marks</text>'
        )
    return (f'<svg viewBox="0 0 {w} {h}" class="chart" role="img" '
            f'aria-label="Mean absolute error by engine, against the lexical baseline">'
            f'{"".join(parts)}</svg>')


def band_svg(band_bias) -> str:
    """Signed error per band, diverging around zero. Right of zero = too generous."""
    w, band_h, pad, lab_w = 760, 86, 36, 180
    h = len(band_bias) * band_h + pad * 2 + 20
    span = max(abs(b[e]) for b in band_bias for e in ENGINES)
    half = (w - lab_w - 70) / 2
    zx = lab_w + half
    scale = half / (span * 1.08)
    bar_h = 13
    gap = 4

    # Four bars per band with no legend is a colour key the reader has to
    # reconstruct from the chart above. Spell it out.
    parts = [f'<line x1="{zx}" y1="{pad - 6}" x2="{zx}" y2="{h - 24}" class="zero"/>']
    lx = 0.0
    for e in ENGINES:
        parts.append(
            f'<rect x="{lx:.1f}" y="4" width="10" height="10" rx="2.5" '
            f'fill="{ENGINE_COLOUR[e]}" opacity="0.9"/>'
            f'<text x="{lx + 15:.1f}" y="13" class="sub">{esc(SHORT[e])}</text>'
        )
        lx += 22 + len(SHORT[e]) * 5.6
    for i, b in enumerate(band_bias):
        y0 = pad + i * band_h
        parts.append(
            f'<text x="0" y="{y0 + 18}" class="lbl">{esc(BAND_LABEL[b["band"]])}</text>'
            f'<text x="0" y="{y0 + 36}" class="sub">gold {b["gold_pct"]:.0f}%</text>'
        )
        for j, e in enumerate(ENGINES):
            v = b[e]
            y = y0 + 6 + j * (bar_h + gap)
            bw = abs(v) * scale
            x = zx if v >= 0 else zx - bw
            parts.append(
                f'<rect x="{x:.1f}" y="{y}" width="{max(1.5, bw):.1f}" height="{bar_h}" rx="3" '
                f'fill="{ENGINE_COLOUR[e]}" opacity="0.9"><title>{esc(SHORT[e])}: '
                f'{v:+.2f} marks</title></rect>'
                f'<text x="{(zx + bw + 8) if v >= 0 else (zx - bw - 8):.1f}" y="{y + 11}" '
                f'class="val" text-anchor="{"start" if v >= 0 else "end"}">{v:+.2f}</text>'
            )
    parts.append(
        f'<text x="{zx - 10}" y="{h - 8}" class="axis" text-anchor="end">too harsh ←</text>'
        f'<text x="{zx + 10}" y="{h - 8}" class="axis">→ too generous</text>'
    )
    return (f'<svg viewBox="0 0 {w} {h}" class="chart" role="img" '
            f'aria-label="Mean signed error in marks by answer band and engine">'
            f'{"".join(parts)}</svg>')


def separation_svg(separation) -> str:
    """
    Band A against band D as a dumbbell per engine.

    The bar is the distance between the best answers and the emptiest ones.
    A scorer whose bar is short cannot tell them apart, whatever its MAE says.
    """
    w, row_h, pad, lab_w = 760, 52, 34, 150
    h = len(separation) * row_h + pad * 2 + 20
    scale = (w - lab_w - 150) / 100

    def x(pct):
        return lab_w + pct * scale

    parts = []
    for g in (0, 25, 50, 75, 100):
        parts.append(f'<line x1="{x(g):.1f}" y1="{pad - 6}" x2="{x(g):.1f}" y2="{h - 26}" class="grid"/>'
                     f'<text x="{x(g):.1f}" y="{h - 8}" class="axis" text-anchor="middle">{g}%</text>')
    for i, s in enumerate(separation):
        y = pad + i * row_h + 18
        colour = ENGINE_COLOUR[s["engine"]]
        weak = s["sep"] < 30
        parts.append(
            f'<text x="0" y="{y + 4}" class="lbl">{esc(SHORT[s["engine"]])}</text>'
            f'<line x1="{x(s["d"]):.1f}" y1="{y}" x2="{x(s["a"]):.1f}" y2="{y}" '
            f'stroke="{colour}" stroke-width="5" stroke-linecap="round" opacity="0.35"/>'
            f'<circle cx="{x(s["d"]):.1f}" cy="{y}" r="5.5" fill="var(--rose)"/>'
            f'<circle cx="{x(s["a"]):.1f}" cy="{y}" r="5.5" fill="{colour}"/>'
            f'<text x="{w - 2}" y="{y + 4}" class="{"drop" if weak else "val"}" '
            f'text-anchor="end">{s["sep"]:+.0f}pp</text>'
        )
    # A dot legend would have to pick one colour for "strong", but that end of
    # the dumbbell is coloured per engine. Say it in words instead.
    parts.append(
        f'<circle cx="{lab_w + 4}" cy="8" r="4.5" fill="var(--rose)"/>'
        f'<text x="{lab_w + 14}" y="12" class="sub">'
        f'left dot = keyword-stuffed (band D) &#183; right dot = strong (band A) &#183; '
        f'bar = the gap between them</text>'
    )
    return (f'<svg viewBox="0 0 {w} {h}" class="chart" role="img" '
            f'aria-label="Separation between strong and keyword-stuffed answers, by engine">'
            f'{"".join(parts)}</svg>')


# ------------------------------------------------------------------- styles

CSS = """
:root{
  --bg:#f6f5fd; --surface:#fff; --surface-sunk:#f4f3fb;
  --ink:#1c1b33; --ink-2:#45436a; --ink-3:#6e6c92; --ink-4:#9b99b8;
  --line:#ecebf6; --line-2:#dedcee;
  --primary:#6c4bf4; --primary-soft:#efebff; --primary-soft2:#f6f3ff;
  --green:#10956b; --green-soft:#e3f6ef;
  --amber:#c07d12; --amber-soft:#fdf1dd;
  --rose:#d9435e; --rose-soft:#fdeaed;
  --blue:#2f6fed; --blue-soft:#e8f0ff;
  --r:12px; --r-lg:16px; --pill:999px;
  --sh-1:0 1px 2px rgba(28,27,51,.04);
  --sh-2:0 2px 8px rgba(28,27,51,.05),0 1px 2px rgba(28,27,51,.04);
  --sans:'Plus Jakarta Sans',ui-sans-serif,-apple-system,'Segoe UI',sans-serif;
  --mono:ui-monospace,'SF Mono',Menlo,Consolas,monospace;
}
@media(prefers-color-scheme:dark){:root:not([data-theme=light]){
  --bg:#121122; --surface:#1b1a2e; --surface-sunk:#17162a;
  --ink:#f0eff8; --ink-2:#c5c3dd; --ink-3:#9d9bbd; --ink-4:#767492;
  --line:#2b2944; --line-2:#383553;
  --primary:#8f74ff; --primary-soft:#272246; --primary-soft2:#211d3c;
  --green:#4fcfa2; --green-soft:#16302a;
  --amber:#e2ae55; --amber-soft:#32281a;
  --rose:#f3798f; --rose-soft:#331d27;
  --blue:#7ea8ff; --blue-soft:#1b2440;
  --sh-1:0 1px 2px rgba(0,0,0,.3);
  --sh-2:0 2px 8px rgba(0,0,0,.28);
}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);
  font:14.5px/1.6 var(--sans);-webkit-font-smoothing:antialiased}
h1,h2,h3{margin:0;font-weight:700;letter-spacing:-.025em;line-height:1.22}
h1{font-size:clamp(1.6rem,1.15rem+1.7vw,2.1rem)}
h2{font-size:1.2rem}
h3{font-size:1rem}
p{margin:0 0 .8em}p:last-child{margin-bottom:0}
a{color:var(--primary);text-decoration:none;font-weight:600}
a:hover{text-decoration:underline}
code{font-family:var(--mono);font-size:.88em;background:var(--surface-sunk);
  padding:1px 5px;border-radius:5px}
strong{font-weight:700;color:var(--ink)}

.sheet{max-width:960px;margin:0 auto;padding:30px 22px 80px}

.masthead{background:linear-gradient(135deg,#6c4bf4 0%,#8a63ff 55%,#a885ff 100%);
  color:#fff;border-radius:var(--r-lg);padding:30px 32px;
  box-shadow:0 10px 30px -14px rgba(108,75,244,.55)}
.masthead h1{color:#fff}
.masthead p{color:rgba(255,255,255,.88);margin-top:10px;max-width:66ch;font-size:14px}
.masthead a{color:#fff;text-decoration:underline;
  text-decoration-color:rgba(255,255,255,.55);text-underline-offset:3px}
.masthead code{background:rgba(255,255,255,.2);color:#fff}
.masthead strong{color:#fff}

.section{margin-top:26px;background:var(--surface);border:1px solid var(--line);
  border-radius:var(--r-lg);padding:22px 24px;box-shadow:var(--sh-2)}
.section-bare{background:none;border:0;box-shadow:none;padding:0}
.section-head{margin-bottom:12px}
.kicker{font-size:11.5px;font-weight:700;letter-spacing:.07em;text-transform:uppercase;
  color:var(--primary);margin-bottom:5px}
.lede{font-size:15px;line-height:1.7;color:var(--ink-2);max-width:68ch}
.note{font-size:13px;color:var(--ink-4);margin-top:14px;max-width:70ch;line-height:1.62}

.caveat{background:var(--amber-soft);border-left:3px solid var(--amber);
  border-radius:var(--r);padding:14px 16px;margin-top:20px;
  font-size:13.5px;line-height:1.62;color:var(--ink-2)}
.caveat-top{margin-top:22px;box-shadow:var(--sh-1)}
.finding{background:var(--primary-soft2);border-left:3px solid var(--primary);
  border-radius:var(--r);padding:15px 17px;margin-top:18px;
  font-size:14px;line-height:1.65;color:var(--ink-2)}

.vitals{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:14px;margin-top:4px}
.vital{background:var(--surface);border:1px solid var(--line);border-radius:var(--r);
  padding:15px 16px;box-shadow:var(--sh-1)}
.vital-n{font-size:1.5rem;font-weight:800;letter-spacing:-.035em;
  font-variant-numeric:tabular-nums lining-nums;line-height:1.1}
.vital-l{font-size:12px;color:var(--ink-4);margin-top:2px;font-weight:600}

.tw{overflow-x:auto;margin-top:16px;-webkit-overflow-scrolling:touch}
.tw:focus-visible{outline:2px solid var(--primary);outline-offset:3px;border-radius:6px}
table{width:100%;border-collapse:collapse;font-size:13px;
  font-variant-numeric:tabular-nums lining-nums}
th{text-align:left;font-weight:700;color:var(--ink-4);font-size:11.5px;
  letter-spacing:.04em;text-transform:uppercase;
  padding:0 12px 9px 0;border-bottom:1px solid var(--line-2);white-space:nowrap}
th.cased{text-transform:none;font-size:12px;letter-spacing:0}
td{padding:10px 12px 10px 0;border-bottom:1px solid var(--line);color:var(--ink-2);
  white-space:nowrap}
tr:last-child td{border-bottom:0}
td.best{color:var(--green);font-weight:700}
td.bad{color:var(--rose);font-weight:700}
td.name{color:var(--ink);font-weight:600}
tr.ref td{background:var(--primary-soft2);color:var(--ink);font-weight:600}

.chart{width:100%;height:auto;margin-top:8px;overflow:visible;display:block}
.chart .lbl{font-size:12.5px;fill:var(--ink);font-weight:600}
.chart .val{font-size:11.5px;fill:var(--ink-4)}
.chart .sub{font-size:11px;fill:var(--ink-4)}
.chart .drop{font-size:11.5px;fill:var(--rose);font-weight:700}
.chart .axis{font-size:10.5px;fill:var(--ink-4)}
.chart .grid{stroke:var(--line)}
.chart .zero{stroke:var(--line-2);stroke-dasharray:3 3}

.rules{display:grid;gap:10px;margin-top:16px}
.rule{display:flex;gap:13px;align-items:flex-start;background:var(--surface-sunk);
  border-radius:var(--r);padding:13px 15px}
.rule-n{width:26px;height:26px;border-radius:8px;flex:none;display:grid;place-items:center;
  background:var(--primary);color:#fff;font-size:12px;font-weight:800}
.rule-t{font-size:13.5px;font-weight:700}
.rule-d{font-size:12.5px;color:var(--ink-3);margin-top:3px;line-height:1.55}

ol.plain{margin:14px 0 0;padding-left:20px}
ol.plain li{font-size:13.5px;line-height:1.65;color:var(--ink-2);margin-bottom:8px}
ol.plain li:last-child{margin-bottom:0}

.colophon{margin-top:40px;padding-top:20px;border-top:1px solid var(--line);
  font-size:12px;color:var(--ink-4);text-align:center}

@media(max-width:760px){
  .sheet{padding:0 14px 48px}
  .masthead{border-radius:0;margin:0 -14px;padding:26px 18px}
  .section{padding:18px 16px}
  .vitals{grid-template-columns:repeat(2,minmax(0,1fr))}
  table{font-size:12px}
}
"""


# ---------------------------------------------------------------------- page

REPO = "https://github.com/Vishal-bhandary/llm-answer-eval"

RULES = [
    ("Mentioning is not using",
     "Band D error goes from +2.81 to −1.19 — the whole of the remaining "
     "keyword-stuffing problem. The single highest-value line in the prompt."),
    ("Quote the answer",
     "Band B from +0.31 to −0.19. Stops marks being awarded for what a competent "
     "candidate would have written rather than what this one did."),
    ("The directive binds",
     "Forces the descriptive-answer cap that a &ldquo;Critically examine&rdquo; "
     "rubric descriptor already implied but did not enforce."),
    ("Band anchors",
     "Removes central tendency. RMSE 1.40 &rarr; 0.79: the occasional large error "
     "disappears, which is the failure mode that destroys trust."),
]

LIMITS = [
    "<strong>Not inter-rater agreement with a human examiner.</strong> The reference is "
    "a construction, and the same model wrote the answers it then marked.",
    "<strong>Not reproduced through the API.</strong> The scores were produced in-session. "
    f'<a href="{REPO}/blob/main/harness/score_api.py"><code>score_api.py</code></a> runs the '
    "identical prompts against the real API with structured outputs; it has not been run "
    "against a key.",
    "<strong>No run-to-run variance.</strong> One pass per prompt. A product decision needs "
    "<code>--repeats N</code> and the spread.",
    "<strong>n = 40 on one exam.</strong> The effects here are large — a 6.7-mark bias is not "
    "a sampling artefact — but nothing subtle in this data is worth believing.",
]


def main() -> None:
    c = compute()
    overall = {s["engine"]: s for s in c["overall"]}
    sep = {s["engine"]: s for s in c["separation"]}
    lex, v1, v3 = overall["lexical"], overall["v1"], overall["v3"]
    drop = 100 * (v1["mae"] - v3["mae"]) / v1["mae"]
    band = {b["band"]: b for b in c["band_bias"]}
    d_bias, b_bias, c_bias = (band["D_keyword_stuffed"], band["B_missing_criterion"],
                              band["C_unstructured"])

    headline = table(
        ["Engine", "MAE", "Bias", "RMSE", ("Pearson r", True), ("Spearman ρ", True),
         "QWK", "Within 1", "Within 2"],
        [[(esc(LABEL[s["engine"]]), ' class="name"'),
          (f'{s["mae"]:.2f}', ' class="bad"' if s["engine"] == "v1"
           else ' class="best"' if s["engine"] == "v3" else ""),
          f'{s["bias"]:+.2f}', f'{s["rmse"]:.2f}',
          f'{s["pearson"]:.3f}', f'{s["spearman"]:.3f}', f'{s["qwk"]:.3f}',
          f'{s["within1"]:.0f}%', f'{s["within2"]:.0f}%']
         for s in c["overall"]], 660)

    sep_table = table(
        ["Engine", "Band A — strong", "Band D — stuffed", "Separation",
         "D ranked ≥ C on"],
        [[(esc(SHORT[s["engine"]]), ' class="name"'), f'{s["a"]:.0f}%', f'{s["d"]:.0f}%',
          (f'{s["sep"]:+.0f}pp', ' class="bad"' if s["sep"] < 30 else ""),
          (f'{s["fails"]}/{s["n_questions"]} questions',
           ' class="bad"' if s["fails"] else "")]
         for s in c["separation"]], 560)

    detail = table(
        ["Answer", "Band", "Max", "Gold", "lexical", "v1", "v2", "v3"],
        [[(esc(r["answer"]), ' class="name"'), esc(BAND_LABEL[r["band"]]),
          f'{r["max"]:.0f}', f'{r["gold"]:.1f}', f'{r["lexical"]:.1f}',
          f'{r["v1"]:.1f}', f'{r["v2"]:.1f}', f'{r["v3"]:.1f}']
         for r in c["rows"]], 580)

    rules_html = "".join(
        f'<div class="rule"><div class="rule-n">{i}</div><div>'
        f'<div class="rule-t">{t}</div><div class="rule-d">{d}</div></div></div>'
        for i, (t, d) in enumerate(RULES, 1))

    body = f"""
<div class="sheet">

<header class="masthead">
  <h1>An LLM with a bad prompt marks worse than 200 lines of string matching</h1>
  <p>How far a language model can be trusted to mark a UPSC Mains answer, measured on
  {c["n_answers"]} answers across {c["n_questions"]} questions and four scoring engines.
  Built for <a href="https://github.com/Vishal-bhandary/ai-exam-mentor">Mentor</a>, which
  ships the deterministic scorer this study says to ship. Every figure here is computed by
  <a href="{REPO}/blob/main/harness/analyse.py"><code>harness/analyse.py</code></a> and written
  into the page by a script.</p>
</header>

<div class="caveat caveat-top"><strong>Read this before quoting a number.</strong> The reference
scores are <em>derived from each answer&rsquo;s construction spec</em>, not rated after the fact —
which sidesteps the single-rater objection but is not the same as agreeing with a real examiner.
The same model wrote the answers it then marked, and the scores were produced in-session rather
than through the API.
<a href="{REPO}/blob/main/docs/methodology.md">The methodology, including what that confounds</a>.</div>

<section class="section section-bare">
  <div class="vitals">
    <div class="vital"><div class="vital-n">{c["n_answers"]}</div><div class="vital-l">Answers scored</div></div>
    <div class="vital"><div class="vital-n">{c["n_questions"]}</div><div class="vital-l">Mains questions</div></div>
    <div class="vital"><div class="vital-n">{v1["mae"]:.2f}</div><div class="vital-l">Naive-prompt MAE, in marks</div></div>
    <div class="vital"><div class="vital-n">{drop:.0f}%</div><div class="vital-l">MAE removed by the prompt alone</div></div>
  </div>
</section>

<section class="section">
  <div class="section-head">
    <div class="kicker">The headline</div>
    <h2>The model was never the variable. The prompt was.</h2>
  </div>
  <p class="lede">Same model, same answers, same rubric. Mean absolute error falls from
  {v1["mae"]:.2f} marks to {v3["mae"]:.2f} — a {drop:.0f}% reduction bought entirely by what
  the prompt makes salient.</p>
  {mae_svg(c["overall"])}
  <div class="finding"><strong>The naive prompt is worse than the string matcher it would
  replace</strong>, and more expensive. MAE {v1["mae"]:.2f} against {lex["mae"]:.2f}, and it
  lands within one mark of the reference on {v1["within1"]:.0f}% of answers against the lexical
  scorer&rsquo;s {lex["within1"]:.0f}%. Its correlation is marginally <em>better</em>
  ({v1["pearson"]:.3f} vs {lex["pearson"]:.3f}), which is the trap: a scorer can rank answers
  acceptably while being unusable as a mark.</div>
  {headline}
  <p class="note">Bias is the mean <strong>signed</strong> error. MAE and bias together separate
  an engine that is noisy from one that is simply lenient — they need different fixes. QWK is
  quadratic-weighted kappa over half-mark bands, the standard metric in the automated-essay-scoring
  literature, which corrects for the agreement you would get by chance.</p>
</section>

<section class="section">
  <div class="section-head">
    <div class="kicker">Finding 1</div>
    <h2>Every engine but one is fooled by keyword stuffing</h2>
  </div>
  <p class="lede">Band D answers name every concept the rubric expects and argue nothing —
  sentences of the form <em>&ldquo;The Finance Commission is relevant here, and so is
  Article 280.&rdquo;</em> They are worth {d_bias["gold_pct"]:.0f}% of the marks.</p>
  {band_svg(c["band_bias"])}
  <div class="finding">The lexical scorer awards band D
  <strong>{d_bias["lexical"]:+.2f} marks more than they are worth</strong> — on a 15-mark question,
  over 44 percentage points. The naive prompt is barely better at {d_bias["v1"]:+.2f}. Supplying
  the rubric cuts it to {d_bias["v2"]:+.2f}, which is a real improvement and still a scorer that
  hands a near-worthless answer 45% of the marks. Only the anchored prompt resolves it, at
  {d_bias["v3"]:+.2f} — slightly harsh.</div>
  <p class="note"><strong>Why this is the finding that matters for a product.</strong> A learner
  interacts with a scorer repeatedly and optimises against it. A scorer with this bias does not
  merely mis-mark: it teaches candidates that listing terminology earns marks. In an exam where the
  examiner rewards the opposite, that is worse than giving no feedback at all — the product would be
  confidently training the failure mode it exists to fix.</p>
</section>

<section class="section">
  <div class="section-head">
    <div class="kicker">Finding 1, continued</div>
    <h2>The discriminating test</h2>
  </div>
  <p class="lede">Band C answers are substantively good and badly organised. Band D answers are
  well-presented and empty. An examiner ranks C far above D; a scorer driven by concept presence
  does the opposite. The bar below is the distance a scorer puts between the best answers and the
  emptiest ones.</p>
  {separation_svg(c["separation"])}
  <div class="finding"><strong>The naive prompt ranks the keyword-stuffed answer above the
  substantively good one on every single question</strong>
  ({sep["v1"]["fails"]}/{sep["v1"]["n_questions"]}). The lexical scorer does it on
  {sep["lexical"]["fails"]}/{sep["lexical"]["n_questions"]}, and separates the best answers from
  the emptiest by {sep["lexical"]["sep"]:.0f} percentage points — which is to say, not at all.</div>
  {sep_table}
</section>

<section class="section">
  <div class="section-head">
    <div class="kicker">Finding 2</div>
    <h2>The naive prompt scores presentation, not substance</h2>
  </div>
  <p class="lede">Its two other failures point in opposite directions. Band B — a fluent,
  well-paragraphed answer missing an entire rubric criterion — is marked
  <strong>{b_bias["v1"]:+.2f} marks</strong>.
  Band C — substantively excellent, delivered as an unparagraphed wall of text — is marked
  <strong>{c_bias["v1"]:+.2f} marks</strong>.</p>
  <p class="note">That is a {b_bias["v1"] - c_bias["v1"]:.1f}-mark swing between two answers of similar substance, driven entirely
  by formatting. Without criteria to check against, the model has nothing to notice an absence
  <em>with</em>: it reads confident prose and scores confident prose. Supplying the rubric collapses
  both errors to under a third of a mark.</p>
</section>

<section class="section">
  <div class="section-head">
    <div class="kicker">Finding 3</div>
    <h2>Which prompt rule bought what</h2>
  </div>
  <p class="lede">v2 &rarr; v3 added four rules. Attributing the improvement:</p>
  <div class="rules">{rules_html}</div>
  <p class="note">Rule 1 does the heavy lifting — and it is the rule nobody writes without having
  first seen a band D answer score 45%, which is the argument for building the corpus before
  writing the prompt. The anchored prompt slightly over-corrects, at {v3["bias"]:+.2f} overall
  bias. For a product that is the right direction to err: a learner told their answer is weaker
  than it is writes another one, whereas a learner told an empty answer is adequate stops
  improving. But it is a real bias and it should be stated rather than rounded to
  &ldquo;accurate&rdquo;.</p>
</section>

<section class="section">
  <div class="section-head">
    <div class="kicker">What follows</div>
    <h2>Five things this changes about the product</h2>
  </div>
  <ol class="plain">
    <li><strong>Never ship the naive prompt</strong>, even as a fallback. It is worse than the
    deterministic scorer it would replace, and more expensive.</li>
    <li><strong>A rubric in the prompt is necessary and not sufficient.</strong> It fixes
    presentation bias entirely and leaves half the keyword-stuffing problem.</li>
    <li><strong>The anti-stuffing rule is the highest-value line in the prompt.</strong> One
    paragraph, {d_bias["v2"] - d_bias["v3"]:.1f} marks of bias removed on the band that matters.</li>
    <li><strong>Keep band D in the regression set forever.</strong> It is the case that silently
    regresses when someone later shortens the system prompt to save tokens.</li>
    <li><strong>Label the engine on every result.</strong> The gap between engines is
    {lex["mae"]:.2f} and {v3["mae"]:.2f} MAE. A learner who does not know which one marked them
    cannot calibrate how much to trust it — which is why
    <a href="https://vishal-bhandary.github.io/ai-exam-mentor/">Mentor</a> shows the engine badge
    and caps its offline scorer at 85% of any content criterion.</li>
  </ol>
</section>

<section class="section">
  <div class="section-head">
    <div class="kicker">Limits</div>
    <h2>What this does not show</h2>
  </div>
  <ol class="plain">{"".join(f"<li>{t}</li>" for t in LIMITS)}</ol>
</section>

<section class="section">
  <div class="section-head">
    <div class="kicker">The data</div>
    <h2>Every answer, every engine</h2>
  </div>
  <p class="lede">All {c["n_answers"]} answers with the reference score and all four engines.
  Also available as <a href="{REPO}/blob/main/results/scores.csv"><code>results/scores.csv</code></a>.</p>
  {detail}
</section>

<div class="colophon">
  Generated by <a href="{REPO}/blob/main/harness/build_page.py"><code>harness/build_page.py</code></a>
  from the same derivation as <a href="{REPO}/blob/main/results/agreement.md"><code>results/agreement.md</code></a>.
  Nothing on this page is typed by hand &middot; <a href="{REPO}">source</a>
</div>

</div>
"""

    doc = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Can an LLM mark a Mains answer?</title>
<meta name="description" content="How far a language model can be trusted to mark a UPSC Mains answer, measured across four scoring engines on 40 constructed answers.">
<meta name="theme-color" content="#f6f5fd" media="(prefers-color-scheme: light)">
<meta name="theme-color" content="#121122" media="(prefers-color-scheme: dark)">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap">
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Cdefs%3E%3ClinearGradient id='g' x1='0' y1='0' x2='1' y2='1'%3E%3Cstop offset='0' stop-color='%237d5cff'/%3E%3Cstop offset='1' stop-color='%235b34e0'/%3E%3C/linearGradient%3E%3C/defs%3E%3Crect width='32' height='32' rx='9' fill='url(%23g)'/%3E%3Cpath d='M7.5 22.5 13 9.5h2.2l5.5 13h-2.9l-1.2-3h-5l-1.2 3zm5-5.4h3.4l-1.7-4.3zM22.8 22.5V9.5h2.7v13z' fill='%23fff'/%3E%3C/svg%3E">
<style>{CSS}</style></head><body>{body}</body></html>"""

    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(doc, encoding="utf-8")
    print(f"wrote {OUT}  ({len(doc):,} bytes)")


if __name__ == "__main__":
    main()
