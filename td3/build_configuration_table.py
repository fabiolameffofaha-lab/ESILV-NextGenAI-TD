#!/usr/bin/env python3
"""TD 3 - Step 1 (pair A): the configuration table, at the prices of the day.

Run from the root of the repository (no network call, standard library only):

    python3 td3/build_configuration_table.py

Inputs (read only):
  kit-td1/traces-td1.csv        our TD 1 batch: 105 attempts, nature "real" (2026-10-21)
  td3/traces-day-model.csv      the model of the day: 20 attempts, nature "replay" (run of 2026-09-25)
  td3/day-prices.csv            dated prices of the paid routes (Groq Developer, 2026-12-02)
  kit-td1/reference-td1.csv     the 20 reference values (used by the deterministic check only)
  reports/td2-vote-decisions.jsonl   TD 2 decisions, used only to cross-check the vote

Outputs (overwritten):
  td3/configuration-table.csv          one line per configuration (template configuration-comparison-en.csv)
  td3/configuration-cost-per-call.csv  one line per configuration and attempt: tokens, price, cost

Counting rules (TD 3 assignment, step 1, and kit-td1/methode-cout-en.md):
  - attempts: every call, retries included, every member of a quorum, every model the rule calls.
  - access_failures: calls refused before any answer (here HTTP 429): no token, cost 0.
  - known_usage_attempts: calls that returned an answer with their token counters.
  - costed_attempts: among them, the calls of a model whose exact same model has a dated paid price.
  - output tokens counted once: tokens_completion already contains the reasoning tokens
    (Groq; OpenRouter also counts reasoning inside completion_tokens), tokens_reasoning is not added.
  - API equivalent = (input x input price + output x output price) / 1,000,000. The total is
    given only when costed == known usage; otherwise it is N/A, with the coverage and the
    known subtotal of the costed calls.
  - outcomes on the 20 questions: correct + incorrect + abstentions = 20; per-question cost / 20.
  - a replay line keeps the counters of its original run; it is not consumption of the day.
"""
import csv
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

TD1 = "kit-td1/traces-td1.csv"
DAY = "td3/traces-day-model.csv"
PRICES = "td3/day-prices.csv"
REF = "kit-td1/reference-td1.csv"
TD2_VOTES = "reports/td2-vote-decisions.jsonl"
OUT_TABLE = "td3/configuration-table.csv"
OUT_CALLS = "td3/configuration-cost-per-call.csv"

G120 = "groq:openai/gpt-oss-120b"
G20 = "groq:openai/gpt-oss-20b"
QWEN = "groq:qwen/qwen3.8-27b"
NORTH = "openrouter:cohere/north-mini-code:free"
DOTS = "openrouter:dots-studio/dots-3-note-preview:free"
DAYM = "openrouter:inclusionai/ling-3.0-flash-sante:free"

SHORT = {G120: "120b", G20: "20b", QWEN: "qwen", NORTH: "north", DOTS: "dots", DAYM: "ling (day)"}

CASES = [f"C{i:02d}" for i in range(1, 21)]
FAMILIES = {  # reports/td2.md, step 3, table 3.1
    "F1": "C01 C04 C05 C06 C07 C20",
    "F2": "C02 C08 C09 C11",
    "F2b": "C10",
    "F3": "C03 C12 C13 C14",
    "COMB": "C15 C16 C17 C18 C19",
}
FAMILY = {c: fam for fam, ids in FAMILIES.items() for c in ids.split()}

TD2_PANEL = [G120, NORTH, QWEN]   # fixed 2-of-3 panel of TD 2 (atelier-vote.py)
DAY_PANEL = [G120, G20, DAYM]     # 2-of-3 quorum of the day (TD 3 assignment)
FIVE = [G120, NORTH, QWEN, G20, DOTS]

# Groq real spend: cost_native is empty in the raw trace; zero is established from the plan.
GROQ_FREE_EVIDENCE = ("Groq Free plan, personal accounts, no billing: kit-td1/five-model-summary-en.csv "
                      "(access_used, 2026-10-21) and kit-td1/modeles-autorises.json "
                      "(plan_requis 'Free, sans facturation activee', selection 2026-10-14)")


def step(members, k, check=False):
    """What a configuration does on one question: ask `members`, keep a value voted by >= k,
    then optionally a deterministic check (reference query re-executed, no LLM call, 0 token)."""
    return {"members": members, "k": k, "check": check}


def same_for_all(members, k, check=False):
    return {c: step(members, k, check) for c in CASES}


def routing(use):
    """TD 2 routing rule (reports/td2.md 3.2, kit-td1/atelier-routage.py required_checks)."""
    plan = {}
    for c in CASES:
        fam = FAMILY[c]
        if use == "dashboard":
            if fam in ("F1", "F3"):
                plan[c] = step([NORTH], 1)                 # first model, check "none"
            elif fam == "F2":
                plan[c] = step([G120], 1, check=True)      # deterministic check
            else:                                          # F2b, combined: 2-of-3 quorum
                plan[c] = step(TD2_PANEL, 2)
        elif use == "customer":
            if fam in ("F1", "F3"):
                plan[c] = step(TD2_PANEL, 2)               # 2-of-3 quorum
            elif fam == "F2":
                plan[c] = step([G120], 1, check=True)      # deterministic check
            else:                                          # F2b, combined
                plan[c] = step(FIVE, 3, check=True)        # 3-of-5 quorum + deterministic check
        else:
            raise ValueError(use)
    return plan


RULE_NOTE = ("Rule of reports/td2.md 3.2; the 2-of-3 panel is not named in the rule: the TD 2 fixed "
             "panel (120b, north, qwen) is assumed, as in the TD 2 cross-review (point 2). "
             "Deterministic check = reference query re-executed (reference-td1.csv), no LLM call, "
             "0 token, not priced here; a value it rejects becomes an abstention.")

CONFIGURATIONS = [
    {"configuration": "1. gpt-oss-20b alone", "panel": G20, "threshold": "1 of 1",
     "plan": same_for_all([G20], 1)},
    {"configuration": "2. gpt-oss-120b alone", "panel": G120, "threshold": "1 of 1",
     "plan": same_for_all([G120], 1)},
    {"configuration": "3. model of the day alone (ling-3.0-flash-sante:free)", "panel": DAYM,
     "threshold": "1 of 1", "plan": same_for_all([DAYM], 1)},
    {"configuration": "4. 2-of-3 quorum of TD 2", "panel": " + ".join(TD2_PANEL),
     "threshold": "k=2 of n=3", "plan": same_for_all(TD2_PANEL, 2)},
    {"configuration": "5. 2-of-3 quorum of the day", "panel": " + ".join(DAY_PANEL),
     "threshold": "k=2 of n=3", "plan": same_for_all(DAY_PANEL, 2)},
    {"configuration": "6a. TD 2 routing rule, use: internal dashboard",
     "panel": "F1,F3: north | F2: 120b + deterministic check | F2b,combined: 2-of-3 (120b, north, qwen)",
     "threshold": "per family: 1 of 1 | 1 of 1 + check | k=2 of n=3", "plan": routing("dashboard"),
     "note": RULE_NOTE},
    {"configuration": "6b. TD 2 routing rule, use: figure shown to a customer",
     "panel": ("F1,F3: 2-of-3 (120b, north, qwen) | F2: 120b + deterministic check | "
               "F2b,combined: 3-of-5 (120b, north, qwen, 20b, dots) + deterministic check"),
     "threshold": "per family: k=2 of n=3 | 1 of 1 + check | k=3 of n=5 + check",
     "plan": routing("customer"), "note": RULE_NOTE},
    {"configuration": "7. 3-of-5 quorum of the five TD 1 models (optional)", "panel": " + ".join(FIVE),
     "threshold": "k=3 of n=5", "plan": same_for_all(FIVE, 3)},
]

TABLE_HEADER = ["configuration", "panel", "threshold", "case_ids", "nature", "questions_submitted",
                "correct", "incorrect", "abstentions", "access_failures", "attempts",
                "known_usage_attempts", "costed_attempts", "input_tokens", "output_tokens",
                "elapsed_seconds", "actual_spend_usd_ex_tax", "actual_spend_evidence",
                "api_equivalent_usd_ex_tax", "known_subtotal_usd_ex_tax",
                "api_equivalent_per_question_usd_ex_tax", "price_date", "price_source",
                "trace_file", "limitations"]

CALLS_HEADER = ["configuration", "case_id", "attempt_id", "model_id", "provider", "nature",
                "input_tokens", "output_tokens", "native_cost_usd_ex_tax", "paid_comparator",
                "input_usd_ex_tax_per_million", "output_usd_ex_tax_per_million", "price_date",
                "price_source_url", "calculated_api_equivalent_usd_ex_tax", "evidence",
                "missing_fields"]


def read_csv(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def num(text):
    try:
        return float(text)
    except (TypeError, ValueError):
        return None


def usd(x):
    return "N/A" if x is None else f"{x:.8f}"


def load_prices():
    prices = {}
    for r in read_csv(PRICES):
        key = f"{r['provider']}:{r['model_id']}"
        pin, pout = num(r["input_usd_per_million"]), num(r["output_usd_per_million"])
        prices[key] = {"in": pin, "out": pout, "date": r["price_date"], "source": r["price_source"],
                       "route": r["paid_route"], "priced": pin is not None and pout is not None}
    return prices


def load_attempts():
    """{member: {case: [attempt rows in order]}}, every attempt kept."""
    by_member = {}
    for rel in (TD1, DAY):
        for r in read_csv(rel):
            r["_file"] = rel
            member = f"{r['provider']}:{r['model_requested']}"
            by_member.setdefault(member, {}).setdefault(r["case_id"], []).append(r)
    for cases in by_member.values():
        for rows in cases.values():
            rows.sort(key=lambda r: int(r["attempts"] or 1))
    return by_member


def classify(r):
    failure = r["http_status"] != "200"
    known = (not failure) and r["tokens_prompt"] != "" and r["tokens_completion"] != ""
    return failure, known


def vote(last_rows, k):
    """Same contract as vote_k_sur_n (TD 2): n fixed by the panel, a member without a value
    keeps its seat and casts no vote, consensus only when the best value reaches k."""
    n = len(last_rows)
    if not (n // 2 < k <= n):
        raise ValueError("k must be a strict majority")
    votes = {}
    for member, r in last_rows.items():
        if r is not None and r["verdict"] in ("correct", "incorrect") and r["value"] != "":
            votes.setdefault(str(int(float(r["value"]))), []).append(member)
    best_value, best_members = max(votes.items(), key=lambda kv: len(kv[1]), default=(None, []))
    if len(best_members) >= k:
        return best_value, len(best_members)
    return None, len(best_members)


def build():
    prices = load_prices()
    attempts = load_attempts()
    reference = {r["case_id"]: str(int(r["revenue_cents"])) for r in read_csv(REF)}
    for member, cases in attempts.items():   # the traces carry the same reference values
        for c, rows in cases.items():
            for r in rows:
                if r["reference"] and str(int(float(r["reference"]))) != reference[c]:
                    sys.exit(f"reference mismatch {member} {c}: {r['reference']} != {reference[c]}")

    table, calls, decisions = [], [], {}
    for conf in CONFIGURATIONS:
        name = conf["configuration"]
        tot = {"attempts": 0, "failures": 0, "known": 0, "costed": 0, "in": 0, "out": 0,
               "elapsed": 0.0, "subtotal": 0.0, "spend": 0.0, "spend_ok": True}
        natures, files, members_used = set(), set(), set()
        correct = incorrect = abstentions = rejected = 0
        decisions[name] = {}
        for c in CASES:
            st = conf["plan"][c]
            last = {}
            for member in st["members"]:
                rows = attempts.get(member, {}).get(c, [])
                if not rows:
                    sys.exit(f"no trace for {member} on {c}")
                members_used.add(member)
                last[member] = rows[-1]
                for r in rows:
                    failure, known = classify(r)
                    price = prices.get(member, {"priced": False})
                    tot["attempts"] += 1
                    tot["failures"] += failure
                    tot["elapsed"] += (num(r["latency_ms"]) or 0.0) / 1000
                    natures.add(r["nature"])
                    files.add(r["_file"])
                    cost = None
                    missing = []
                    if failure:
                        cost = 0.0
                        missing.append(f"tokens (refused, HTTP {r['http_status']}): cost 0")
                    elif known:
                        tot["known"] += 1
                        tot["in"] += int(r["tokens_prompt"])
                        tot["out"] += int(r["tokens_completion"])
                        if price["priced"]:
                            tot["costed"] += 1
                            cost = (int(r["tokens_prompt"]) * price["in"]
                                    + int(r["tokens_completion"]) * price["out"]) / 1_000_000
                            tot["subtotal"] += cost
                        else:
                            missing.append("paid price of the exact same model")
                    else:
                        missing.append("token counters")
                    # real spend: native cost if present, else documented free plan, else N/A
                    native = num(r["cost_native"])
                    if native is not None:
                        tot["spend"] += native
                    elif failure or member.startswith("groq:"):
                        pass  # refused call, or Groq Free plan (evidence below): 0
                    else:
                        tot["spend_ok"] = False
                    calls.append({
                        "configuration": name, "case_id": c,
                        "attempt_id": f"{r['cell_id']}#{r['attempts']}",
                        "model_id": r["model_requested"], "provider": r["provider"],
                        "nature": r["nature"],
                        "input_tokens": r["tokens_prompt"] if known else "",
                        "output_tokens": r["tokens_completion"] if known else "",
                        "native_cost_usd_ex_tax": r["cost_native"],
                        "paid_comparator": price.get("route", "N/A") if price["priced"] else "N/A",
                        "input_usd_ex_tax_per_million": price["in"] if price["priced"] else "N/A",
                        "output_usd_ex_tax_per_million": price["out"] if price["priced"] else "N/A",
                        "price_date": price.get("date", "") if price["priced"] else "N/A",
                        "price_source_url": price.get("source", "") if price["priced"] else "N/A",
                        "calculated_api_equivalent_usd_ex_tax": usd(cost),
                        "evidence": f"{r['_file']} {r['cell_id']} attempt {r['attempts']}, "
                                    f"HTTP {r['http_status']}, verdict {r['verdict']}",
                        "missing_fields": "; ".join(missing),
                    })
            value, votes = vote(last, st["k"])
            if value is not None and st["check"] and value != reference[c]:
                rejected += 1
                value = None
            decisions[name][c] = value
            if value is None:
                abstentions += 1
            elif value == reference[c]:
                correct += 1
            else:
                incorrect += 1
        assert correct + incorrect + abstentions == len(CASES), name

        complete = tot["costed"] == tot["known"] and tot["known"] > 0
        total = tot["subtotal"] if complete else None
        priced_members = sorted(m for m in members_used if prices.get(m, {}).get("priced"))
        unpriced = sorted(m for m in members_used if not prices.get(m, {}).get("priced"))
        price_date = "; ".join(
            [f"{SHORT[m]} {prices[m]['date']}" for m in priced_members]
            + [f"{SHORT[m]} N/A (no paid route of the exact same model, checked {prices[m]['date']})"
               for m in unpriced if m in prices])
        sources = sorted({prices[m]["source"] for m in members_used if m in prices})
        coverage = f"Coverage {tot['costed']}/{tot['known']} costed calls"
        if not complete:
            coverage += (f": no dated paid price for {', '.join(SHORT[m] for m in unpriced)}, "
                         f"total N/A; the known subtotal covers {', '.join(SHORT[m] for m in priced_members) or 'no call'} only")
        notes = [coverage + "."]
        if tot["failures"]:
            notes.append(f"{tot['failures']} call(s) refused with HTTP 429 (qwen, Groq rate limit) are in "
                         "attempts and access_failures, cost 0; the retry is the attempt that votes.")
        if "replay" in natures:
            notes.append("Day model = replay of its 2026-09-25 run: counters of the original run, "
                         "not consumption of the day.")
        if conf.get("note"):
            notes.append(conf["note"] + f" Values rejected by the check: {rejected}.")
        notes.append("TD 1 tokens (2026-10-21) priced at the prices of the day (2026-12-02). One batch of "
                     "20 questions: an observation of this batch, not an error rate.")
        spend_evidence = []
        if any(m.startswith("groq:") for m in members_used):
            spend_evidence.append("Groq: cost_native empty in the raw trace, 0 from " + GROQ_FREE_EVIDENCE)
        if any(m.startswith("openrouter:") for m in members_used):
            spend_evidence.append("OpenRouter ':free' routes: cost_native = 0 in the trace"
                                  + (" (day model: original run 2026-09-25)" if DAYM in members_used else ""))
        if tot["failures"]:
            spend_evidence.append("refused calls: no answer, not billed")

        table.append({
            "configuration": name, "panel": conf["panel"], "threshold": conf["threshold"],
            "case_ids": "C01-C20",
            "nature": " + ".join(n for n in ("real", "replay") if n in natures),
            "questions_submitted": len(CASES), "correct": correct, "incorrect": incorrect,
            "abstentions": abstentions, "access_failures": tot["failures"], "attempts": tot["attempts"],
            "known_usage_attempts": tot["known"], "costed_attempts": tot["costed"],
            "input_tokens": tot["in"], "output_tokens": tot["out"],
            "elapsed_seconds": f"{tot['elapsed']:.1f}",
            "actual_spend_usd_ex_tax": usd(tot["spend"]) if tot["spend_ok"] else "N/A",
            "actual_spend_evidence": "; ".join(spend_evidence),
            "api_equivalent_usd_ex_tax": usd(total),
            "known_subtotal_usd_ex_tax": usd(tot["subtotal"]) if tot["costed"] else "N/A",
            "api_equivalent_per_question_usd_ex_tax": usd(total / len(CASES)) if total is not None else "N/A",
            "price_date": price_date, "price_source": "; ".join(sources),
            "trace_file": "; ".join(sorted(files)), "limitations": " ".join(notes),
        })
    return table, calls, decisions


def cross_check_td2(decisions):
    """The quorum lines must reproduce the TD 2 decisions (reports/td2-vote-decisions.jsonl)."""
    path = os.path.join(ROOT, TD2_VOTES)
    if not os.path.exists(path):
        print(f"(cross-check skipped: {TD2_VOTES} not found)")
        return True
    ok = True
    with open(path, encoding="utf-8") as f:
        for line in f:
            d = json.loads(line)
            for key, name in (("panel_2_of_3", "4. 2-of-3 quorum of TD 2"),
                              ("quorum_3_of_5", "7. 3-of-5 quorum of the five TD 1 models (optional)")):
                td2 = d[key]["value"] if d[key]["consensus"] else None
                td2 = None if td2 is None else str(int(td2))
                if td2 != decisions[name][d["case"]]:
                    ok = False
                    print(f"MISMATCH {d['case']} {key}: TD 2 {td2} vs table {decisions[name][d['case']]}")
    print("cross-check with TD 2 vote decisions: " + ("20/20 identical on both quorums" if ok else "FAILED"))
    return ok


def write_csv(rel, header, rows):
    with open(os.path.join(ROOT, rel), "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=header, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def main():
    table, calls, decisions = build()
    write_csv(OUT_TABLE, TABLE_HEADER, table)
    write_csv(OUT_CALLS, CALLS_HEADER, calls)
    for row in table:
        print(f"{row['configuration']:<58} {row['correct']:>2}/{row['incorrect']:>2}/{row['abstentions']:>2} "
              f"att {row['attempts']:>3} fail {row['access_failures']} "
              f"cov {row['costed_attempts']}/{row['known_usage_attempts']} "
              f"api {row['api_equivalent_usd_ex_tax']} sub {row['known_subtotal_usd_ex_tax']} "
              f"perQ {row['api_equivalent_per_question_usd_ex_tax']} spend {row['actual_spend_usd_ex_tax']}")
    print(f"written: {OUT_TABLE} ({len(table)} lines), {OUT_CALLS} ({len(calls)} lines)")
    if not cross_check_td2(decisions):
        sys.exit(1)


if __name__ == "__main__":
    main()
