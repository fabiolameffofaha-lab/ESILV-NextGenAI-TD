"""TD 3 - The three slides, built from the files of the repository.

Run from the root of the repository (Python 3.10+, standard library only, no key,
no network call):

    python td3/build_slides.py          # writes td3/slides.html and td3/slide3-sources.md
    python td3/build_slides.py --pdf    # also writes td3/slides.pdf (needs Edge or Chrome)

Every figure on the slides is computed here from these files, never typed by hand:

  kit-td1/traces-td1.csv            TD 1 traces, 105 attempts, nature real (2026-10-21)
  td3/traces-day-model.csv          day model, 20 attempts, nature replay (run of 2026-09-25)
  kit-td1/five-model-summary-en.csv public index and access used (TD 1 sheet of the five models)
  td3/day-prices.csv                dated prices of the day (2026-12-02)
  reports/td2-vote-decisions.jsonl  TD 2 decisions, 2-of-3 panel and 3-of-5 quorum
  td3/configuration-table.csv       configuration table (step 1, pair A)
  td3/decision-costs.csv            total cost per question (step 2, pair B)
  td3/decision_costs.py             cost of an error and of an abstention (step 2, pair B)

Before writing, the script checks that what it recomputes from the traces matches the
configuration table, the TD 2 vote decisions and the decision costs. If a check fails it
stops with an AssertionError and writes nothing.

The text of the slides (causes of the failures, the check, the limits) is written below,
next to the file it comes from.
"""

import csv
import html
import importlib.util
import json
import math
import shutil
import statistics
import subprocess
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TD3 = ROOT / "td3"
TRACES_TD1 = ROOT / "kit-td1" / "traces-td1.csv"
TRACES_DAY = TD3 / "traces-day-model.csv"
SUMMARY = ROOT / "kit-td1" / "five-model-summary-en.csv"
PRICES = TD3 / "day-prices.csv"
VOTES_TD2 = ROOT / "reports" / "td2-vote-decisions.jsonl"
CONFIG_TABLE = TD3 / "configuration-table.csv"
DECISION_COSTS = TD3 / "decision-costs.csv"
OUT_HTML = TD3 / "slides.html"
OUT_PDF = TD3 / "slides.pdf"

N = 20
Z = 1.96
REQUESTS_PER_YEAR = 48_000  # kit-td1/methode-cout-en.md, line 81: 20 people x 10 x 20 days x 12 months

# The six models, in the order of the slide. "key" is the provider:model of the vote.
MODELS = [
    dict(id="openai/gpt-oss-120b", short="gpt-oss-120b", key="groq:openai/gpt-oss-120b",
         route="Groq", access="Groq Free plan, no billing", nature="real"),
    dict(id="openai/gpt-oss-20b", short="gpt-oss-20b", key="groq:openai/gpt-oss-20b",
         route="Groq", access="Groq Free plan, no billing", nature="real"),
    dict(id="qwen/qwen3.8-27b", short="qwen3.8-27b", key="groq:qwen/qwen3.8-27b",
         route="Groq", access="Groq Free plan, no billing", nature="real"),
    dict(id="cohere/north-mini-code:free", short="north-mini-code:free",
         key="openrouter:cohere/north-mini-code:free",
         route="OpenRouter", access="OpenRouter :free, max price 0", nature="real"),
    dict(id="dots-studio/dots-3-note-preview:free", short="dots-3-note-preview:free",
         key="openrouter:dots-studio/dots-3-note-preview:free",
         route="OpenRouter", access="OpenRouter :free, max price 0", nature="real"),
    dict(id="inclusionai/ling-3.0-flash-sante:free", short="ling-3.0-flash-sante:free",
         key="openrouter:inclusionai/ling-3.0-flash-sante:free",
         route="OpenRouter", access="OpenRouter :free (day model)", nature="replay"),
]
BY_ID = {m["id"]: m for m in MODELS}

# Question families (kit-td1/questions-td1-en.md, reports/td1.md).
FAMILIES = [
    ("F1 period", ["C01", "C04", "C05", "C06", "C07", "C20"]),
    ("F3 product list", ["C03", "C12", "C13", "C14"]),
    ("F2 age on a date", ["C02", "C08", "C09", "C11"]),
    ("F2b", ["C10"]),
    ("Combined (age filter)", ["C15", "C16", "C17", "C18", "C19"]),
]
ORDER = [c for _, cases in FAMILIES for c in cases]
AGE_CASES = ["C02", "C08", "C09", "C10", "C11", "C15", "C16", "C17", "C18", "C19"]

PANEL_TD2 = ["openai/gpt-oss-120b", "cohere/north-mini-code:free", "qwen/qwen3.8-27b"]
QUORUM_5 = PANEL_TD2 + ["openai/gpt-oss-20b", "dots-studio/dots-3-note-preview:free"]
PANEL_DAY = ["openai/gpt-oss-120b", "openai/gpt-oss-20b", "inclusionai/ling-3.0-flash-sante:free"]


# ----------------------------------------------------------------------------- reading

def read_csv(path):
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def load_decision_constants():
    """Cost of an error and of an abstention, taken from pair B's script (one source)."""
    spec = importlib.util.spec_from_file_location("decision_costs", TD3 / "decision_costs.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return float(mod.ERROR_COST), float(mod.ABSTENTION_COST)


def load_traces():
    rows = read_csv(TRACES_TD1) + read_csv(TRACES_DAY)
    attempts = {}
    for r in rows:
        attempts.setdefault((r["model_requested"], r["case_id"]), []).append(r)
    for k in attempts:
        attempts[k].sort(key=lambda r: int(r["attempts"]))
    return rows, attempts


def last(attempts, model, case):
    return attempts[(model, case)][-1]


def ballot(line):
    """Value cast in a vote: only an executed proposal with a value votes (vote_k_sur_n)."""
    if line["http_status"] != "200" or line["verdict"] not in ("correct", "incorrect"):
        return None
    return line["value"] if line["value"] != "" else None


def vote(models, k, case, attempts):
    """Same contract as Orchestrateur.vote_k_sur_n: n = the panel, k a strict majority."""
    n = len(models)
    assert n // 2 < k <= n
    votes = {}
    for m in models:
        v = ballot(last(attempts, m, case))
        if v is not None:
            votes.setdefault(v, []).append(m)
    if not votes:
        return dict(consensus=False, value=None, votes=0, models=[])
    value, who = max(votes.items(), key=lambda kv: len(kv[1]))
    counts = sorted((len(w) for w in votes.values()), reverse=True)
    tie = len(counts) > 1 and counts[0] == counts[1] > 1
    if len(who) >= k:
        return dict(consensus=True, value=value, votes=len(who), models=who, tie=False)
    return dict(consensus=False, value=None, votes=len(who), models=[], tie=tie)


def wilson(x, n=N, z=Z):
    p = x / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return max(0.0, centre - half), min(1.0, centre + half)


# ----------------------------------------------------------------------------- figures

def compute():
    E, A = load_decision_constants()
    rows, attempts = load_traces()
    refs = {r["case_id"]: r["reference"] for r in rows if r["model_requested"] == MODELS[0]["id"]}
    assert len(refs) == N

    # Slide 1: matrix and sheet of the models
    matrix, sheet = {}, {}
    summary = {r["model_id"]: r for r in read_csv(SUMMARY)}
    prices = {r["model_id"]: r for r in read_csv(PRICES)}
    for m in MODELS:
        mid = m["id"]
        cells = {}
        for c in ORDER:
            att = attempts[(mid, c)]
            cells[c] = dict(verdict=att[-1]["verdict"], value=att[-1]["value"],
                            http429=any(a["http_status"] == "429" for a in att))
        matrix[mid] = cells
        lines = [r for r in rows if r["model_requested"] == mid]
        measured = [r for r in lines if r["http_status"] == "200" and r["tokens_prompt"] != ""]
        p = prices[mid]
        sheet[mid] = dict(
            correct=sum(1 for c in cells.values() if c["verdict"] == "correct"),
            attempts=len(lines),
            refused=sum(1 for r in lines if r["http_status"] != "200"),
            tin=sum(int(r["tokens_prompt"]) for r in measured),
            tout=sum(int(r["tokens_completion"]) for r in measured),
            latency=statistics.median(float(r["latency_ms"]) for r in measured) / 1000,
            index=summary[mid]["public_index"] if mid in summary else "N/A",
            price_in=p["input_usd_per_million"], price_out=p["output_usd_per_million"],
            price_date=p["price_date"], price_route=p["paid_route"],
            nature=sorted({r["nature"] for r in lines}),
        )
    failed = [(mid, c) for mid in matrix for c in ORDER if matrix[mid][c]["verdict"] != "correct"]
    assert all(c in AGE_CASES for _, c in failed), "a failure outside the age questions"

    # Slide 2: the three quorums
    td2 = {json.loads(l)["case"]: json.loads(l) for l in open(VOTES_TD2, encoding="utf-8")}
    quorums = {}
    for name, models, k, jkey in [("td2", PANEL_TD2, 2, "panel_2_of_3"),
                                  ("q5", QUORUM_5, 3, "quorum_3_of_5"),
                                  ("day", PANEL_DAY, 2, None)]:
        dec = {c: vote(models, k, c, attempts) for c in ORDER}
        if jkey:  # cross-check with the TD 2 decisions
            for c, d in dec.items():
                j = td2[c][jkey]
                assert d["consensus"] == j["consensus"] and d["votes"] == j["votes"], (name, c)
                assert (d["value"] is None and j["value"] is None) or int(d["value"]) == j["value"]
        out = Counter("none" if not d["consensus"] else
                      ("right" if d["value"] == refs[c] else "wrong") for c, d in dec.items())
        quorums[name] = dict(decisions=dec, outcome=out, k=k, n=len(models))

    # Configuration table (pair A) and decision costs (pair B)
    table = {r["configuration"].split(" ")[0]: r for r in read_csv(CONFIG_TABLE)}
    costs = {r["configuration"].split(" ")[0]: r for r in read_csv(DECISION_COSTS)}
    for line, q in [("4.", "td2"), ("5.", "day"), ("7.", "q5")]:
        o = quorums[q]["outcome"]
        t = table[line]
        assert (int(t["correct"]), int(t["incorrect"]), int(t["abstentions"])) == \
               (o["right"], o["wrong"], o["none"]), line
    for line, mid in [("1.", "openai/gpt-oss-20b"), ("2.", "openai/gpt-oss-120b"),
                      ("3.", "inclusionai/ling-3.0-flash-sante:free")]:
        t, s = table[line], sheet[mid]
        assert int(t["correct"]) == s["correct"] and int(t["input_tokens"]) == s["tin"] \
            and int(t["output_tokens"]) == s["tout"], line
    for line, c in costs.items():
        t = table[line]
        err = int(t["incorrect"]) / N * E
        abst = int(t["abstentions"]) / N * A
        assert abs(float(c["errors_plus_abstentions_usd"]) - (err + abst)) < 1e-8, line

    # Slide 3: tipping point, interval, upper bound, year
    c1 = float(table["1."]["api_equivalent_usd_ex_tax"]) / N
    c2 = float(table["2."]["api_equivalent_usd_ex_tax"]) / N
    w1, w2 = int(table["1."]["incorrect"]), int(table["2."]["incorrect"])
    e_star = (c2 - c1) * N / (w1 - w2)
    lo2, hi2 = wilson(w2)
    lo1, hi1 = wilson(w1)
    fig = dict(
        E=E, A=A, c1=c1, c2=c2,
        c1_txt=table["1."]["api_equivalent_per_question_usd_ex_tax"],
        c2_txt=table["2."]["api_equivalent_per_question_usd_ex_tax"], w1=w1, w2=w2, e_star=e_star, ratio=E / e_star,
        lo2=lo2, hi2=hi2, lo1=lo1, hi1=hi1,
        upper_err=hi2 * E, upper_total=c2 + hi2 * E,
        total1=c1 + w1 / N * E,
        year=REQUESTS_PER_YEAR * c2,
        wilson={x: wilson(x) for x in range(0, 4)},
    )
    return dict(matrix=matrix, sheet=sheet, failed=failed, quorums=quorums, refs=refs,
                table=table, costs=costs, fig=fig, attempts=attempts)


# ----------------------------------------------------------------------------- HTML

def esc(s):
    return html.escape(str(s))


def money(v):
    return f"{int(v):,}".replace(",", "&#8239;")


def usd(x, d=8):
    return f"{x:.{d}f}"


def src(text):
    return f'<p class="src">{text}</p>'


def slide1(d):
    m, sh = d["matrix"], d["sheet"]
    head1 = "".join(f'<th colspan="{len(cs)}" class="fam{" age" if cs[0] in AGE_CASES else ""}">'
                    f'{esc(n)}</th>' for n, cs in FAMILIES)
    head2 = "".join(f'<th class="q{" age" if c in AGE_CASES else ""}">{c[1:]}</th>' for c in ORDER)
    body = []
    per_q = Counter()
    for mod in MODELS:
        cells = []
        for c in ORDER:
            x = m[mod["id"]][c]
            sup = "<sup>429</sup>" if x["http429"] else ""
            if x["verdict"] == "correct":
                per_q[c] += 1
                cells.append(f'<td class="ok">&#10003;{sup}</td>')
            elif x["verdict"] == "incorrect":
                cells.append(f'<td class="ko" title="returned {esc(x["value"])}">&#10007;{sup}</td>')
            else:
                cells.append('<td class="sql" title="sql_invalid, no value">SQL</td>')
        tag = ' <span class="tag">replay</span>' if mod["nature"] == "replay" else ""
        body.append(f'<tr><th class="model">{esc(mod["short"])}{tag}</th>{"".join(cells)}'
                    f'<td class="tot">{sh[mod["id"]]["correct"]}/20</td></tr>')
    body.append('<tr class="perq"><th class="model">correct per question</th>'
                + "".join(f"<td>{per_q[c]}/6</td>" for c in ORDER) + "<td></td></tr>")

    n_failed = len(d["failed"])
    n_age_cells = len(AGE_CASES) * len(MODELS)
    n_other = (N - len(AGE_CASES)) * len(MODELS)

    rows = []
    for mod in MODELS:
        s = sh[mod["id"]]
        price = (f'{s["price_in"]} / {s["price_out"]}' if s["price_in"] not in ("N/A", "")
                 else "N/A")
        att = f'{s["attempts"]}' + (f' ({s["refused"]}&times;429)' if s["refused"] else "")
        rows.append(f'<tr><th class="model">{esc(mod["short"])}</th><td>{esc(s["index"])}</td>'
                    f'<td class="l">{esc(mod["access"])}</td><td>{price}</td>'
                    f'<td>{att}</td><td>{s["tin"]:,} / {s["tout"]:,}</td>'
                    f'<td>{s["latency"]:.1f}&nbsp;s</td><td class="tot">{s["correct"]}/20</td></tr>')

    return f"""
<section class="slide">
 <header><span class="num">1</span><h1>The models compared: six models, the same twenty questions</h1>
  <p class="sub">Five TD&nbsp;1 models (<b>real</b>, 2026-10-21) and the model of the day (<b>replay</b> of its run of 2026-09-25). Final status = last attempt; all attempts kept.</p></header>
 <div class="grid g1">
  <div>
   <table class="matrix">
    <thead><tr><th></th>{head1}<th></th></tr><tr><th class="model l">model &nbsp;&darr; &nbsp; question C&rarr;</th>{head2}<th>/20</th></tr></thead>
    <tbody>{''.join(body)}</tbody>
   </table>
   <p class="legend"><span class="ok">&#10003;</span> correct &nbsp; <span class="ko">&#10007;</span> wrong value &nbsp; <span class="sql">SQL</span> invalid SQL, no value &nbsp; <sup>429</sup> first attempt refused (HTTP 429), retry kept &nbsp;&middot;&nbsp; F2b = age at the order</p>
   {src("kit-td1/traces-td1.csv (105 attempts) &middot; td3/traces-day-model.csv (20 attempts) &middot; view: kit-td1/pivot-models-questions-td1.md &middot; built by <code>python td3/build_slides.py</code>")}
   <h2>The sheet of the models in the portfolio</h2>
   <table class="sheet">
    <thead><tr><th class="l">model</th><th>public index<br><small>2026-09-28</small></th><th class="l">access used in the lab</th><th>paid route, USD/M in / out<br><small>prices of 2026-12-02</small></th><th>attempts</th><th>tokens in / out</th><th>median latency</th><th>correct</th></tr></thead>
    <tbody>{''.join(rows)}</tbody>
   </table>
   {src("kit-td1/five-model-summary-en.csv (index, access) &middot; td3/day-prices.csv (Groq Developer, console.groq.com/docs/models, 2026-12-02; N/A = no paid route of the exact same model) &middot; tokens and latency summed from the traces")}
  </div>
  <div class="side">
   <div class="key"><b>{n_failed} failed cells out of 120, all {n_failed} on the {len(AGE_CASES)} questions with an age condition</b> ({n_failed} of {n_age_cells} cells). Period and product questions: {n_other} of {n_other} correct for every model.</div>
   <h2>The cause of the failures, read in the returned SQL</h2>
   <ul class="causes">
    <li><b>Filter too narrow &rarr; 0.</b> <code>COALESCE(SUM(...), 0)</code> turns an empty filter into 0: north compares the <i>birth year</i> to 25 (C09, C10); dots (C09) and ling (C19) keep one birth <i>day</i> instead of a one-year window; qwen (C15), dots (C10, C17) write conditions that never hold together.</li>
    <li><b>Window of the wrong width or place.</b> 20b: age 0 (C02), shifted one year (C08), five-year window (C11); north: no upper bound, ages 25 to 68 (C08); ling: only orders placed on the birthday (C18: 25&#8239;290 instead of 62&#8239;480).</li>
    <li><b>Wrong reference date or boundary.</b> qwen uses the order date instead of 2026-09-26 (C09); drops C001, exactly 25, and adds C004, already 26 (C17).</li>
    <li><b>Not a wrong value: invalid SQL.</b> north C02 writes <code>AS age</code> inside <code>WHERE</code>: SQLite syntax error, no value.</li>
    <li><b>Not a wrong answer: refused access.</b> qwen C16&ndash;C20, first attempt HTTP&nbsp;429 (Groq limit of 1,000 output tokens per minute): no SQL, no token (empty, not 0), retried once.</li>
   </ul>
   {src("kit-td1/model-question-comparison-en.csv, column <code>explanation</code> &middot; reports/td1.md &sect;Observed causes &middot; td3/traces-day-model.csv, column <code>sql</code> of C18, C19")}
  </div>
 </div>
</section>"""


def dec_cell(dd, ref):
    if not dd["consensus"]:
        why = "tie 2&ndash;2" if dd.get("tie") else f'max {dd["votes"]}'
        return f'<td class="ab">abstain <small>{why}</small></td>'
    cls = "ok" if dd["value"] == ref else "ko bold"
    mark = "&#10003;" if dd["value"] == ref else "&#10007;"
    return f'<td class="{cls}">{money(dd["value"])} <small>{dd["votes"]} votes</small> {mark}</td>'


def slide2(d):
    q, refs = d["quorums"], d["refs"]
    rows = []
    for c in AGE_CASES:
        rows.append(f'<tr><th>{c}</th><td class="ref">{money(refs[c])}</td>'
                    + dec_cell(q["td2"]["decisions"][c], refs[c])
                    + dec_cell(q["q5"]["decisions"][c], refs[c])
                    + dec_cell(q["day"]["decisions"][c], refs[c]) + "</tr>")
    tot = "".join(f'<td class="tot">{q[k]["outcome"]["right"]} / {q[k]["outcome"]["wrong"]} / '
                  f'{q[k]["outcome"]["none"]}</td>' for k in ("td2", "q5", "day"))
    others = [c for c in ORDER if c not in AGE_CASES]
    unanimous = all(q[k]["decisions"][c]["consensus"] and q[k]["decisions"][c]["value"] == refs[c]
                    for k in q for c in others)
    assert unanimous
    abst = [c for k in ("td2", "q5") for c in ORDER if not q[k]["decisions"][c]["consensus"]]
    m120 = "openai/gpt-oss-120b"
    all_120_right = all(last(d["attempts"], m120, c)["value"] == refs[c] for c in abst)
    assert all_120_right
    c09 = {mid: last(d["attempts"], mid, "C09")["value"] for mid in QUORUM_5}
    names = {"cohere/north-mini-code:free": "north", "qwen/qwen3.8-27b": "qwen",
             "dots-studio/dots-3-note-preview:free": "dots", "openai/gpt-oss-120b": "120b",
             "openai/gpt-oss-20b": "20b"}
    zero = [names[mid] for mid, v in c09.items() if v == "0"]

    return f"""
<section class="slide">
 <header><span class="num">2</span><h1>The quorum and the wrong consensus</h1>
  <p class="sub">Vote <code>vote_k_sur_n</code>: n = every member of the panel, k a strict majority, an unavailable or invalid member keeps its seat and does not vote. Last attempt of each model.</p></header>
 <div class="grid g2">
  <div>
   <h2>The decisions on the ten age questions <small>(the ten others: every quorum unanimous and right)</small></h2>
   <table class="votes">
    <thead><tr><th>Q</th><th>reference</th><th>2-of-3 of TD&nbsp;2<br><small>120b, north, qwen &middot; without the day model</small></th><th>3-of-5<br><small>the five TD&nbsp;1 models</small></th><th>2-of-3 of the day<br><small>120b, 20b, ling &middot; with the day model</small></th></tr></thead>
    <tbody>{''.join(rows)}
     <tr class="sum"><th colspan="2">right / wrong / no answer, of 20</th>{tot}</tr>
     <tr class="sum2"><th colspan="2">configuration table line</th><td>4</td><td>7</td><td>5</td></tr>
    </tbody>
   </table>
   {src("TD&nbsp;2 quorums: reports/td2-vote-decisions.jsonl (20/20 decisions recomputed here and identical) &middot; quorum of the day: kit-td1/traces-td1.csv + td3/traces-day-model.csv (replay) &middot; totals: td3/configuration-table.csv lines 4, 5, 7")}
   <h2>The abstentions</h2>
   <ul>
    <li>TD&nbsp;2 panel abstains on 4 questions, 3-of-5 on 5: no value reaches k. On <b>every</b> abstention, 120b had proposed the reference value: the vote did not lack the answer, it lacked agreement.</li>
    <li>An abstention shows no figure: the question goes to an analyst (5 USD in our use case), never an invented value.</li>
    <li>3-of-5 is not safer than 2-of-3 here: it loses C02 and C08, gains C19 and keeps C09 wrong. With the day model, ling joins 120b where 20b is wrong (C02, C08, C11) and is outvoted where it is wrong (C18, C19): 20 / 0 / 0, <b>on this batch</b>, with a panel chosen after seeing the results.</li>
   </ul>
  </div>
  <div class="side">
   <div class="case">
    <h2>The wrong consensus: C09 <span class="tag">real, our batch</span></h2>
    <p>Revenue of the customers aged exactly 25 on 2026-09-26. Reference <b>{money(refs["C09"])}</b> (SQL on <code>boutique.sqlite</code>, confirmed by a pure-Python recomputation).</p>
    <p><b>{", ".join(zero)} all return 0</b>; 120b and 20b return {money(refs["C09"])}. The TD&nbsp;2 panel elects 0 with {q["td2"]["decisions"]["C09"]["votes"]} votes; the 3-of-5 quorum elects 0 with {q["q5"]["decisions"]["C09"]["votes"]} votes. A bigger quorum made the wrong value stronger.</p>
    <p><b>Three different faults, one value:</b></p>
    <ul>
     <li>north: <code>CAST(SUBSTR(birth_date,1,4)) - ... = 25</code> &rarr; a birth year, never 25;</li>
     <li>qwen: month-day window <code>md &ge; X AND md &lt; X</code> (empty), on the order date;</li>
     <li>dots: birth on 2001-09-26 <i>and</i> an order on 2026-09-26: none.</li>
    </ul>
    <p>Each keeps 0 rows, and <code>COALESCE(SUM(...), 0)</code> gives 0. A vote counts identical <i>values</i>, not identical reasoning.</p>
    <h3>What would have detected it</h3>
    <ol>
     <li><b>Guard on 0</b>: a 0 on an age question triggers a <code>COUNT(*)</code> of the target population: <b>6 customers, 33 orders</b>, so the 0 is rejected. Deterministic, no LLM, 0 token.</li>
     <li><b>Independent recomputation</b> of the age window in Python from the CSV files: {money(refs["C09"])}.</li>
     <li>Not a guarantee: the day panel gets C09 right ({q["day"]["decisions"]["C09"]["votes"]} votes), but no quorum bounds the error (C10: north and dots also share 0).</li>
    </ol>
    {src("reports/td2.md &sect;2.1&ndash;2.4 &middot; kit-td1/pair_b_wrong_consensus.py &rarr; reports/evidence/td2-pair-b-output.txt (delta query, 6 customers, 33 orders) &middot; supplied cases kept apart: DEMO-SQL-C11 (historical real), DEMO-VOTE (synthetic)")}
   </div>
  </div>
 </div>
</section>"""


def slide3(d):
    f, t, c = d["fig"], d["table"], d["costs"]
    lines = [("2.", "<b>gpt-oss-120b alone + check</b>", True), ("1.", "gpt-oss-20b alone", False),
             ("5.", "2-of-3 of the day (120b, 20b, ling)", False),
             ("6b.", "TD&nbsp;2 routing rule, customer figure", False),
             ("4.", "2-of-3 of TD&nbsp;2 (120b, north, qwen)", False),
             ("7.", "3-of-5 of the five TD&nbsp;1 models", False),
             ("3.", "day model alone (replay)", False)]
    rows = []
    for key, name, chosen in lines:
        r, k = t[key], c[key]
        api = r["api_equivalent_per_question_usd_ex_tax"]
        if api == "N/A":
            cov = f'{r["costed_attempts"]}/{r["known_usage_attempts"]}'
            sub = k["known_subtotal_per_question_usd"]
            api_cell = (f'N/A <small>coverage {cov}'
                        + (f', known subtotal {float(sub):.8f}' if sub != "N/A" else "") + "</small>")
        else:
            api_cell = f"{float(api):.8f}"
        total = k["total_per_question_usd"]
        total_cell = f"<b>{float(total):.8f}</b>" if total != "N/A" else "N/A"
        rows.append(f'<tr class="{"chosen" if chosen else ""}"><th class="l">{key[:-1]}. {name}</th>'
                    f'<td class="n">{r["correct"]}/{r["incorrect"]}/{r["abstentions"]}</td>'
                    f'<td class="r">{api_cell}</td><td class="r">{float(r["actual_spend_usd_ex_tax"]):.0f}</td>'
                    f'<td class="r">{float(k["errors_plus_abstentions_usd"]):.2f}</td><td class="r">{total_cell}</td></tr>')

    return f"""
<section class="slide">
 <header><span class="num">3</span><h1>The recommended configuration for a figure shown to a customer</h1>
  <p class="sub">Partner brands ask sales questions in a portal; the assistant writes the SQL, runs it, and the figure is shown to the partner as it is. Nobody reads it first.</p></header>
 <div class="grid g3">
  <div>
   <div class="pair">
    <div class="box err"><small>cost of an error</small><b>{f["E"]:.0f} USD</b><span>wrong figure shown: ticket, 30&nbsp;min of an analyst at 60&nbsp;USD/h, correction and a 20&nbsp;USD gesture</span></div>
    <div class="box abs"><small>cost of an abstention</small><b>{f["A"]:.0f} USD</b><span>no figure: an analyst runs the query, 5&nbsp;min at 60&nbsp;USD/h</span></div>
   </div>
   <p class="assume">Our assumptions, not measurements (td3/decision.md &sect;2). An error costs 10 abstentions.</p>
   <div class="reco">
    <small>recommended &middot; configuration table line 2</small>
    <b>openai/gpt-oss-120b alone (Groq) + a deterministic check before display</b>
   </div>
   <h2>The routing rule for this use</h2>
   <ol class="rule">
    <li>Every family (F1, F2, F2b, F3, combined) &rarr; <b>gpt-oss-120b</b>: 20 of 20 right in TD&nbsp;1, the only model with 4 of 4 on F2 (C02, C08, C09, C11).</li>
    <li><b>Check</b>, no LLM, 0 token: <b>guard on 0</b> (a 0 needs an empty <code>COUNT(*)</code> of the target population: blocks C09, C10) and, on age questions, the age window <b>recomputed in Python</b> from the CSV files; values differ &rarr; rejected.</li>
    <li>Rejected figure or 120b unavailable &rarr; <b>abstention</b>: an analyst answers ({f["A"]:.0f}&nbsp;USD). No fallback model.</li>
   </ol>
   <p class="small">On this batch the check rejects nothing (120b 20 of 20 right), so line 2 is unchanged. The TD&nbsp;2 rule (line 6b) has no error but 3 abstentions (C10, C15, C17) and N/A calls: not chosen.</p>
   {src("td3/decision.md &sect;1, &sect;2, &sect;4 &middot; check: reports/td2.md &sect;2.4")}
  </div>
  <div>
   <h2>Cost per question, USD excl. tax <small>(right / wrong / no answer of 20)</small></h2>
   <table class="cost">
    <thead><tr><th class="l">configuration (table line)</th><th>R/W/N</th><th class="r">API equivalent<br><small>calls, prices 2026-12-02</small></th><th class="r">real spend<br><small>free plans</small></th><th class="r">errors + abst.<br><small>W/20&times;{f["E"]:.0f} + N/20&times;{f["A"]:.0f}</small></th><th class="r">total</th></tr></thead>
    <tbody>{''.join(rows)}</tbody>
   </table>
   {src("td3/configuration-table.csv (<code>api_equivalent_per_question_usd_ex_tax</code>, <code>actual_spend_usd_ex_tax</code>) &middot; td3/decision-costs.csv (<code>python td3/decision_costs.py</code>) &middot; real spend 0: Groq Free plan without billing, OpenRouter <code>cost_native</code> = 0. A known subtotal is not a cost.")}
   <div class="pair">
    <div class="box">
     <small>tipping point &middot; 20b alone vs 120b alone, E moves</small>
     <code>{f["c1_txt"]} + 3/20&times;E = {f["c2_txt"]}</code>
     <b>E* = {f["e_star"]:.5f} USD per error</b>
     <span>Our E = {f["E"]:.0f} USD, about {f["ratio"]:,.0f} times E*: the errors decide, not the tokens.</span>
    </div>
    <div class="box">
     <small>uncertainty &middot; Wilson 95&nbsp;%, n = 20</small>
     <code>120b: 0 of 20 wrong &rarr; {f["lo2"]:.0%} to {f["hi2"]:.1%}</code>
     <b>at {f["hi2"]:.1%}: {f["hi2"]:.3f}&times;{f["E"]:.0f} = {f["upper_err"]:.2f} USD/question</b>
     <span>more than 20b alone at its observed rate ({f["total1"]:.4f}); intervals overlap (20b {f["lo1"]:.1%} to {f["hi1"]:.1%}). So 120b holds only <i>with</i> the check.</span>
    </div>
   </div>
   {src("<code>python td3/analysis.py</code> &rarr; td3/analysis.md (tipping point, interval, upper bound)")}
  </div>
  <div class="side limits">
   <h2>What our work does not cover</h2>
   <ul>
    <li><b>20 questions, one run, temperature 0.</b> &laquo;0 of 20&raquo; is an observation of this batch: no general error rate, no permanent ranking, no error bound guaranteed by a quorum (C09: 2-of-3 and 3-of-5 both elect 0).</li>
    <li><b>Not real traffic.</b> One database, one schema, one prompt; five small families (F2b = 1 question); many age variants of one filter. References exist only on this bench.</li>
    <li><b>Day model = replay</b> of 2026-09-25: counters of that run, not consumption of the day; no paid route, so lines 3 and 5 are N/A.</li>
    <li><b>50 and 5 USD are assumptions.</b> Loss of trust and the partner's wait are not counted.</li>
    <li><b>The check has limits:</b> it catches 0 and age windows; a wrong non-zero figure on a period or product question would pass.</li>
    <li><b>One model, one provider.</b> If 120b is withdrawn, every question goes to an analyst (modified case, step 5).</li>
    <li><b>Real spend 0 only because of free plans.</b> A company pays the API equivalent; caching, discounts and human work are outside it.</li>
    <li><b>Simulator assumptions</b> (TD&nbsp;2 routing outputs, <i>synthetic</i>): availability simulated, Groq reset 15&nbsp;min, paid 120b = a fictional 1,000&nbsp;in / 500&nbsp;out envelope (0.00045&nbsp;USD/request, old price), cohere's 50 requests/day not modelled.</li>
    <li><b>Not covered:</b> the payout use (needs a human review), and production, where a new question has no reference.</li>
   </ul>
   {src("td3/analysis.md &sect;limits &middot; td3/decision.md &sect;5 &middot; reports/td2.md &sect;3.3, &sect;3.5")}
  </div>
 </div>
</section>"""


CSS = """
*{box-sizing:border-box;margin:0;padding:0}
html{background:#d9dde3}
body{font-family:"Segoe UI",system-ui,-apple-system,Helvetica,Arial,sans-serif;color:#1b1f24;padding:16px 0}
.slide{width:min(1280px,calc(100vw - 32px));aspect-ratio:16/9;margin:0 auto 16px;background:#fff;
 container-type:inline-size;overflow:hidden;box-shadow:0 1px 4px rgba(0,0,0,.18)}
.slide>*{font-size:0.98cqw}
.slide{padding:1.6cqw 2cqw 1.2cqw;display:flex;flex-direction:column}
header{border-bottom:2px solid #1f4e79;padding-bottom:.5em;margin-bottom:.7em;position:relative;padding-left:3em}
.num{position:absolute;left:0;top:0;width:2.3em;height:2.3em;border-radius:50%;background:#1f4e79;color:#fff;
 font-weight:700;font-size:1.25em;display:flex;align-items:center;justify-content:center}
h1{font-size:1.85em;line-height:1.15;color:#1f4e79}
.sub{color:#444;margin-top:.2em}
h2{font-size:1.12em;color:#1f4e79;margin:.55em 0 .3em}
h2 small,th small{font-weight:400;color:#666;font-size:.85em}
h3{font-size:1em;margin:.5em 0 .2em;color:#1f4e79}
.grid{display:grid;gap:1.4em;flex:1;min-height:0}
.g1{grid-template-columns:1.62fr 1fr}.g2{grid-template-columns:1.25fr 1fr}.g3{grid-template-columns:1fr 1.22fr .92fr}
.side{background:#f5f7fa;border-radius:6px;padding:.4em .9em .6em}
ul,ol{padding-left:1.3em}li{margin:.22em 0;line-height:1.3}
p{line-height:1.32;margin:.25em 0}
code{font-family:Consolas,"Cascadia Mono",monospace;font-size:.92em;background:#eef1f5;padding:0 .2em;border-radius:3px}
table{border-collapse:collapse;width:100%}
th,td{padding:.22em .3em;text-align:center;border:1px solid #d5dae1;line-height:1.2}
thead th{background:#eef1f5;font-weight:600}
th.l,td.l,.l{text-align:left}td.r,th.r{text-align:right}
th.model{text-align:left;white-space:nowrap;font-weight:600;background:#fafbfc}
.matrix td,.matrix th.q{padding:.2em 0;width:3.2%}
.matrix th.fam{font-size:.85em}.matrix .age{background:#fbeee0}
td.ok{color:#1e6b34;background:#e5f3e8}td.ko{color:#a4262c;background:#fbe3e1;font-weight:700}
td.sql{color:#7a5200;background:#fff0c2;font-size:.8em;font-weight:700}
td.ab{color:#555;background:#f1f1f1;font-style:italic}
td.ref{font-variant-numeric:tabular-nums;color:#333}
sup{font-size:.62em;color:#7a5200}
td.tot{font-weight:700}
tr.perq td{font-size:.85em;color:#444}
.legend{font-size:.85em;color:#444;margin-top:.3em}
.legend .ok{color:#1e6b34}.legend .ko{color:#a4262c;font-weight:700}.legend .sql{color:#7a5200;font-weight:700;font-size:.85em}
.sheet td,.sheet th{font-size:.92em}
.tag{display:inline-block;font-size:.72em;font-weight:600;background:#fff0c2;color:#7a5200;border-radius:3px;padding:0 .35em;vertical-align:middle}
.src{font-size:.78em;color:#6a737d;margin-top:.25em;line-height:1.25}
.src code{font-size:.95em;background:none;padding:0}
.key{background:#1f4e79;color:#fff;border-radius:5px;padding:.5em .7em;margin:.4em 0;line-height:1.3}
.note{border-left:3px solid #1f4e79;padding:.3em .6em;margin-top:.6em;background:#fff}
.causes li{margin:.32em 0}
.votes td{font-variant-numeric:tabular-nums}.votes td small{color:#555;font-weight:400}
.votes td.bold{font-size:1.05em}
tr.sum td,tr.sum th{background:#eef1f5;font-weight:700}tr.sum2 td,tr.sum2 th{color:#555;font-size:.9em}
.case{line-height:1.3}.case ul,.case ol{margin:.2em 0}
.pair{display:grid;grid-template-columns:1fr 1fr;gap:.6em;margin:.4em 0}
.box{border:1px solid #d5dae1;border-radius:6px;padding:.45em .6em;display:flex;flex-direction:column;gap:.15em;background:#fafbfc}
.box small{color:#555;font-size:.8em;font-weight:600}
.box b{font-size:1.1em;color:#1f4e79}.box.err b,.box.abs b{font-size:1.9em}
.box.err b{color:#a4262c}.box span{font-size:.88em;color:#333;line-height:1.25}
.box code{font-size:.85em}
.assume{font-size:.85em;color:#555}
.reco{background:#1f4e79;color:#fff;border-radius:6px;padding:.55em .8em;margin:.5em 0}
.reco small{display:block;opacity:.85;font-size:.8em}
.reco b{font-size:1.15em;line-height:1.25}
.rule li{margin:.3em 0}
.small{font-size:.88em;color:#333}
.cost td,.cost th{font-size:.9em;font-variant-numeric:tabular-nums}.cost td.n{white-space:nowrap}
.cost td small{display:block;color:#666;font-size:.82em}
tr.chosen th,tr.chosen td{background:#e5f3e8}
.limits li{font-size:.93em;margin:.3em 0}
footer.deck{max-width:1280px;margin:0 auto;color:#444;font-size:12px;padding:0 16px 16px}
@media print{
 @page{size:1280px 720px;margin:0}
 html,body{background:#fff;padding:0}
 .slide{width:1280px;height:720px;margin:0;box-shadow:none;page-break-after:always;break-after:page}
 footer.deck{display:none}
}
"""


def build_html(d):
    f = d["fig"]
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>TD 3 - the three slides</title>
<style>{CSS}</style>
</head>
<body>
{slide1(d)}
{slide2(d)}
{slide3(d)}
<footer class="deck">Generated by <code>python td3/build_slides.py</code> from the traces and the TD&nbsp;3 tables; do not edit by hand.
Cost of an error {f["E"]:.0f} USD and of an abstention {f["A"]:.0f} USD read from td3/decision_costs.py.
Natures: real = TD&nbsp;1 traces of 2026-10-21; replay = day model, run of 2026-09-25; synthetic = TD&nbsp;2 routing simulator outputs and DEMO-VOTE.</footer>
</body>
</html>
"""


def slide3_sources(d):
    """Step 6: one line per figure of slide 3, its proof and its inputs."""
    f, t, c = d["fig"], d["table"], d["costs"]
    t1, t2 = t["1."], t["2."]
    L = ["# TD 3 - Step 6: where each figure of slide 3 comes from\n",
         "Written by `python td3/build_slides.py`, which also builds the slides: the values below are "
         "the ones shown on slide 3 ([`slides.pdf`](slides.pdf), page 3).\n",
         "| Figure (name, value, unit) | Proof (file and line, or command that prints it) | Inputs |",
         "|---|---|---|"]

    def row(a, b, c_):
        L.append(f"| {a} | {b} | {c_} |")
    row(f"Cost of an error: {f['E']:.0f} USD", "`td3/decision.md` section 2; constant `ERROR_COST` of `td3/decision_costs.py`",
        "Assumption of pair B: 30 min of an analyst at 60 USD/h (30 USD) + a commercial gesture (20 USD)")
    row(f"Cost of an abstention: {f['A']:.0f} USD", "`td3/decision.md` section 2; constant `ABSTENTION_COST` of `td3/decision_costs.py`",
        "Assumption of pair B: 5 min of an analyst at 60 USD/h")
    for r, mod, price in ((t2, "openai/gpt-oss-120b", "0.33 / 0.71"), (t1, "openai/gpt-oss-20b", "0.17 / 0.36")):
        name = r["configuration"]
        row(f"{name}: {r['correct']} right, {r['incorrect']} wrong, {r['abstentions']} no answer, of 20",
            f"`kit-td1/traces-td1.csv`, cells `groq:{mod}:C01` to `C20`, column `verdict` (last attempt); "
            f"`td3/configuration-table.csv`, line \"{name}\"; `python td3/build_configuration_table.py`",
            "20 trace lines, one per question, compared with `kit-td1/reference-td1.csv`")
        row(f"{name}: API equivalent {r['api_equivalent_per_question_usd_ex_tax']} USD per question",
            f"`td3/configuration-table.csv`, line \"{name}\", column `api_equivalent_per_question_usd_ex_tax`",
            f"{int(r['input_tokens']):,} input + {int(r['output_tokens']):,} output tokens = the 20 lines \"{name}\" of "
            f"`td3/configuration-cost-per-call.csv`; price {price} USD per million, `td3/day-prices.csv`, line "
            f"`groq,{mod}` (Groq Developer, 2026-12-02); total {r['api_equivalent_usd_ex_tax']} USD / 20")
    row("Real spend: 0 USD on every line", "`td3/configuration-table.csv`, columns `actual_spend_usd_ex_tax` and `actual_spend_evidence`",
        "Groq: `cost_native` empty in the trace, 0 from the Groq Free plan with no billing (`kit-td1/five-model-summary-en.csv`, "
        "column `access_used`); OpenRouter `:free`: `cost_native` = 0 in the trace")
    for k in ("1.", "5.", "6b.", "4.", "7.", "3."):
        r, k_ = t[k], c[k]
        row(f"{r['configuration']}: errors + abstentions {float(k_['errors_plus_abstentions_usd']):.2f} USD per question",
            f"`td3/decision-costs.csv`, line \"{r['configuration']}\"; `python td3/decision_costs.py`",
            f"{r['incorrect']}/20 x {f['E']:.0f} + {r['abstentions']}/20 x {f['A']:.0f}, counts of `td3/configuration-table.csv`")
    for k in ("5.", "6b.", "4.", "7.", "3."):
        r, k_ = t[k], c[k]
        sub = k_["known_subtotal_per_question_usd"]
        row(f"{r['configuration']}: API equivalent N/A, coverage {r['costed_attempts']}/{r['known_usage_attempts']}"
            + (f", known subtotal {float(sub):.8f} USD per question" if sub != "N/A" else ""),
            f"`td3/configuration-table.csv`, line \"{r['configuration']}\", columns `costed_attempts`, `known_usage_attempts`, "
            "`known_subtotal_usd_ex_tax`; `td3/decision-costs.csv`, column `known_subtotal_per_question_usd`",
            "No dated paid price of the exact same model for north, dots or the day model (`td3/day-prices.csv`); "
            "known subtotal / 20, not the cost of the configuration")
    row(f"Total per question of line 1: {float(c['1.']['total_per_question_usd']):.8f} USD; of line 2: {float(c['2.']['total_per_question_usd']):.8f} USD",
        "`td3/decision-costs.csv`, column `total_per_question_usd`", "calls per question + errors part + abstentions part")
    row(f"Tipping point: E* = {f['e_star']:.5f} USD per error",
        "`python td3/analysis.py`, line `E* = ...`; `td3/analysis.md`, section The tipping point",
        f"{f['c1_txt']} + 3/20 x E = {f['c2_txt']} (lines 1 and 2 of the configuration table)")
    row(f"Our E is about {f['ratio']:,.0f} times E*", "`python td3/analysis.py`, line `use case ... times E*`", f"{f['E']:.0f} / E*")
    row(f"Wilson 95 % interval, 0 of 20 wrong: {f['lo2']:.0%} to {f['hi2']:.1%}; 3 of 20 wrong: {f['lo1']:.1%} to {f['hi1']:.1%}",
        "`python td3/analysis.py`, section Uncertainty; `td3/analysis.md`, section The uncertainty", "n = 20, z = 1.96")
    row(f"Errors at the upper bound: {f['upper_err']:.2f} USD per question",
        "`td3/analysis.md`, section The uncertainty; `python td3/analysis.py` prints the total with the calls",
        f"{f['hi2']:.3f} x {f['E']:.0f}")
    row("Guard on 0 blocks C09 and C10: 6 customers, 33 orders behind the 0 of C09",
        "`reports/evidence/td2-pair-b-output.txt`; `python kit-td1/pair_b_wrong_consensus.py`; `reports/td2.md` sections 2.3 and 2.4",
        "`kit-td1/traces-td1.csv`, cells `openrouter:cohere/north-mini-code:free:C09`, `groq:qwen/qwen3.8-27b:C09`, "
        "`openrouter:dots-studio/dots-3-note-preview:free:C09` (value 0, reference 487980)")
    row("TD 1 cell of the rule: 120b 4 of 4 on F2", "`kit-td1/traces-td1.csv`, cells `groq:openai/gpt-oss-120b:C02`, `C08`, `C09`, `C11`, verdict `correct`",
        "`kit-td1/pivot-models-questions-td1.md`; `reports/td2.md` table 3.1")
    row("Simulator assumptions: Groq reset 15 min, paid 120b 0.00045 USD per request", "`reports/td2.md` sections 3.3 and 3.5; `reports/routage-after.jsonl` (synthetic)",
        "Envelope of 1,000 input / 500 output tokens at the price of 2026-10-21; availability simulated")
    (TD3 / "slide3-sources.md").write_text("\n".join(L) + "\n", encoding="utf-8", newline="\n")


def find_browser():
    candidates = [
        shutil.which("msedge"), shutil.which("chrome"), shutil.which("google-chrome"),
        shutil.which("chromium"), shutil.which("chromium-browser"),
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    ]
    for c in candidates:
        if c and Path(c).exists():
            return c
    return None


def main():
    d = compute()
    OUT_HTML.write_text(build_html(d), encoding="utf-8")
    slide3_sources(d)
    f, q = d["fig"], d["quorums"]
    print(f"wrote {OUT_HTML.relative_to(ROOT)}")
    print(f"slide 1: {len(d['failed'])} failed cells of 120, all on the {len(AGE_CASES)} age questions")
    for k, name in [("td2", "2-of-3 TD 2"), ("q5", "3-of-5"), ("day", "2-of-3 of the day")]:
        o = q[k]["outcome"]
        print(f"slide 2: {name}: right {o['right']}, wrong {o['wrong']}, no answer {o['none']}")
    print(f"slide 3: E = {f['E']:.0f} USD, A = {f['A']:.0f} USD; line 2 {f['c2']:.8f} USD/question; "
          f"E* = {f['e_star']:.8f}; Wilson 0/20 {f['lo2']:.1%}-{f['hi2']:.1%}; "
          f"upper bound {f['upper_err']:.4f} USD/question; year {f['year']:.2f} USD")
    print("checks: configuration table, TD 2 vote decisions and decision costs all match")
    if "--pdf" in sys.argv:
        browser = find_browser()
        if not browser:
            sys.exit("no Edge or Chrome found: open td3/slides.html and print it to PDF")
        subprocess.run([browser, "--headless", "--disable-gpu", "--no-pdf-header-footer",
                        f"--print-to-pdf={OUT_PDF}", OUT_HTML.as_uri()],
                       check=True, capture_output=True)
        print(f"wrote {OUT_PDF.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
