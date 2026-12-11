"""TD 3 - Step 3 (pair C): tipping point and uncertainty.

Run from the root of the repository, no network:

    python td3/analysis.py

Reads only files of the repository:
  - kit-td1/traces-td1.csv      (real TD 1 traces, five models)
  - td3/traces-day-model.csv    (replayed traces of the day model)
  - td3/day-prices.csv          (prices of the day, 2026-12-02)

It recomputes, for the configurations used by the analysis, the outcomes
(right / wrong / no answer out of 20) and the API-equivalent cost of the calls,
so that pair C can check the figures of pairs A and B. The cost of an error and
the cost of an abstention are those of the use case of td3/decision.md
(constants USE_CASE_* below).
"""

import csv
import math
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TRACES_TD1 = ROOT / "kit-td1" / "traces-td1.csv"
TRACES_DAY = ROOT / "td3" / "traces-day-model.csv"
PRICES_DAY = ROOT / "td3" / "day-prices.csv"

N_QUESTIONS = 20
Z = 1.96

# Use case of td3/decision.md (pair B). Keep these two figures equal to the decision.
USE_CASE = "figure shown to the customer"
USE_CASE_ERROR_USD = 50.0        # td3/decision.md section 2: analyst ticket + commercial gesture
USE_CASE_ABSTENTION_USD = 5.0    # td3/decision.md section 2: analyst runs the query by hand

M120 = "openai/gpt-oss-120b"
M20 = "openai/gpt-oss-20b"
COHERE = "cohere/north-mini-code:free"
QWEN = "qwen/qwen3.8-27b"
DAY = "inclusionai/ling-3.0-flash-sante:free"


def read_csv(path):
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def load_prices():
    prices = {}
    for row in read_csv(PRICES_DAY):
        try:
            prices[row["model_id"]] = (float(row["input_usd_per_million"]),
                                       float(row["output_usd_per_million"]),
                                       row["price_date"], row["price_source"])
        except ValueError:  # N/A: no paid route of the exact same model
            prices[row["model_id"]] = None
    return prices


def load_traces():
    rows = read_csv(TRACES_TD1) + read_csv(TRACES_DAY)
    by_model = {}
    for r in rows:
        by_model.setdefault(r["model_requested"], []).append(r)
    return by_model


def final_line(lines, case):
    """Last attempt of a model on a question (the retry after an HTTP 429)."""
    cand = [r for r in lines if r["case_id"] == case]
    return max(cand, key=lambda r: int(r["attempts"]))


def value_of(line):
    """The value the model returned, or None (no answer, refused call)."""
    if line["http_status"] != "200" or line["value"] == "":
        return None
    return line["value"]


def calls_and_cost(models, by_model, prices):
    attempts = failures = known = costed = 0
    tin = tout = 0
    subtotal = 0.0
    for m in models:
        for r in by_model[m]:
            attempts += 1
            if r["http_status"] != "200" or r["tokens_prompt"] == "":
                failures += 1
                continue
            known += 1
            i, o = int(r["tokens_prompt"]), int(r["tokens_completion"])
            tin += i
            tout += o
            if prices.get(m):
                costed += 1
                subtotal += (i * prices[m][0] + o * prices[m][1]) / 1_000_000
    total = subtotal if costed == known else None
    return dict(attempts=attempts, access_failures=failures, known=known,
                costed=costed, input_tokens=tin, output_tokens=tout,
                subtotal=subtotal, total=total)


def outcomes_single(model, by_model, refs):
    c = Counter()
    for case, ref in refs.items():
        v = value_of(final_line(by_model[model], case))
        c["none" if v is None else ("right" if v == ref else "wrong")] += 1
    return c


def outcomes_quorum(models, k, by_model, refs):
    c = Counter()
    for case, ref in refs.items():
        votes = Counter(v for m in models
                        if (v := value_of(final_line(by_model[m], case))) is not None)
        best = votes.most_common(1)
        if not best or best[0][1] < k:
            c["none"] += 1
        else:
            c["right" if best[0][0] == ref else "wrong"] += 1
    return c


def wilson(x, n=N_QUESTIONS, z=Z):
    p = x / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return max(0.0, centre - half), min(1.0, centre + half)


def total_cost(per_q_calls, wrong, none, e=USE_CASE_ERROR_USD, a=USE_CASE_ABSTENTION_USD):
    return per_q_calls + wrong / N_QUESTIONS * e + none / N_QUESTIONS * a


def main():
    prices = load_prices()
    by_model = load_traces()
    refs = {r["case_id"]: r["reference"] for r in by_model[M120]}

    configs = [
        ("1 gpt-oss-20b alone", [M20], None),
        ("2 gpt-oss-120b alone", [M120], None),
        ("3 day model alone", [DAY], None),
        ("4 2-of-3 TD2 (120b, cohere, qwen)", [M120, COHERE, QWEN], 2),
        ("5 2-of-3 day (120b, 20b, day model)", [M120, M20, DAY], 2),
    ]
    table = {}
    print("== Figures recomputed from the traces (check against the table of pair A / B)")
    for name, models, k in configs:
        cc = calls_and_cost(models, by_model, prices)
        oc = (outcomes_single(models[0], by_model, refs) if k is None
              else outcomes_quorum(models, k, by_model, refs))
        per_q = None if cc["total"] is None else cc["total"] / N_QUESTIONS
        table[name] = (per_q, oc)
        cost = "N/A" if per_q is None else f"{cc['total']:.6f} USD, {per_q:.8f} USD/question"
        print(f"{name}: attempts {cc['attempts']}, access failures {cc['access_failures']}, "
              f"coverage {cc['costed']}/{cc['known']}, tokens {cc['input_tokens']}+{cc['output_tokens']}, "
              f"known subtotal {cc['subtotal']:.6f} USD, API-equivalent {cost}; "
              f"right {oc['right']}, wrong {oc['wrong']}, no answer {oc['none']} "
              f"(sum {sum(oc.values())})")

    # ---- Tipping point: line 1 (20b alone) vs line 2 (120b alone), E moves.
    print("\n== Tipping point, number that moves: E, the cost of an error")
    (c1, o1), (c2, o2) = table["1 gpt-oss-20b alone"], table["2 gpt-oss-120b alone"]
    d_calls = c2 - c1
    d_wrong = o1["wrong"] - o2["wrong"]
    d_none = o2["none"] - o1["none"]
    e_star = (d_calls + d_none / N_QUESTIONS * USE_CASE_ABSTENTION_USD) * N_QUESTIONS / d_wrong
    print(f"calls per question: 20b {c1:.8f}, 120b {c2:.8f}, difference {d_calls:.8f} USD")
    print(f"wrong: 20b {o1['wrong']} of 20, 120b {o2['wrong']} of 20; no answer: {o1['none']} and {o2['none']} of 20")
    print(f"equation: {c1:.8f} + {o1['wrong']}/20 x E = {c2:.8f} + {o2['wrong']}/20 x E")
    print(f"E* = {d_calls:.8f} x 20 / {d_wrong} = {e_star:.8f} USD per error")
    print(f"use case '{USE_CASE}': E = {USE_CASE_ERROR_USD} USD, "
          f"{USE_CASE_ERROR_USD / e_star:,.0f} times E*")

    # ---- Tipping point 2: price of the 120b calls moves (20b price fixed), E fixed.
    p_star = c1 + d_wrong / N_QUESTIONS * USE_CASE_ERROR_USD
    print(f"\n== Tipping point, number that moves: cost of the 120b calls per question (E = {USE_CASE_ERROR_USD})")
    print(f"120b alone stays cheaper while its calls cost less than {p_star:.6f} USD per question "
          f"(today {c2:.8f}, i.e. {p_star / c2:,.0f} times the price of the day)")

    # ---- Tipping point 3: frequency of wrong answers of the 20b moves, E fixed.
    f_star = d_calls / USE_CASE_ERROR_USD
    print(f"\n== Tipping point, number that moves: frequency of wrong answers of the 20b (E = {USE_CASE_ERROR_USD})")
    print(f"20b alone is cheaper only below {f_star:.8f} wrong answers per question "
          f"(1 in {1 / f_star:,.0f}); measured {o1['wrong']} of 20")
    print(f"rule of three, 0 wrong of 20: about 3/20 = {3 / N_QUESTIONS:.0%}")

    # ---- Uncertainty
    print("\n== Uncertainty, Wilson 95 % interval, n = 20")
    for x in range(0, 4):
        lo, hi = wilson(x)
        print(f"{x} of 20: {x / N_QUESTIONS:.0%} observed, interval {lo:.1%} to {hi:.1%}")
    lo, hi = wilson(o2["wrong"])
    print(f"\nRecommended 120b alone: {o2['wrong']} of 20 wrong, interval {lo:.1%} to {hi:.1%}")
    t_obs = total_cost(c2, o2["wrong"], o2["none"])
    t_up = c2 + hi * USE_CASE_ERROR_USD + o2["none"] / N_QUESTIONS * USE_CASE_ABSTENTION_USD
    print(f"total per question, observed rate: {t_obs:.6f} USD; at the upper bound {hi:.1%}: {t_up:.4f} USD")
    t1 = total_cost(c1, o1["wrong"], o1["none"])
    lo1, hi1 = wilson(o1["wrong"])
    print(f"20b alone: {o1['wrong']} of 20 wrong, interval {lo1:.1%} to {hi1:.1%}; "
          f"total per question observed {t1:.4f} USD, at its lower bound "
          f"{c1 + lo1 * USE_CASE_ERROR_USD:.4f} USD")


if __name__ == "__main__":
    main()
