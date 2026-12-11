"""TD 3 - Step 5: the modified case (openai/gpt-oss-120b withdrawn, HTTP 404).

Run from the root of the repository (standard library only, no network call):

    python td3/build_modified_case.py

It reuses the counting code of step 1 (td3/build_configuration_table.py) on the same traces,
with one change: every call to openai/gpt-oss-120b becomes one refused call (HTTP 404, no
value, no token, cost 0). The first table (td3/configuration-table.csv) is read, not rewritten.

Outputs (overwritten):
  td3/modified-case-table.csv   same columns as the configuration table
  td3/modified-case.md          the new table, the new decision, the difference line by line
"""
import csv
import importlib.util
import os

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


def load(name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


T = load("build_configuration_table")
D = load("decision_costs")
E, A = float(D.ERROR_COST), float(D.ABSTENTION_COST)
N = len(T.CASES)
OUT_TABLE = "td3/modified-case-table.csv"
OUT_MD = "td3/modified-case.md"
FACT = "td3/modified-case-en.md"
LINE8 = "8. gpt-oss-20b alone + deterministic check (next model, modified case only)"


def withdrawn_attempts():
    """The traces of step 1, with each question sent to 120b turned into one refused call."""
    attempts = ORIGINAL_LOAD()
    for case in T.CASES:
        base = attempts[T.G120][case][0]
        row = dict(base)
        row.update({"http_status": "404", "verdict": "not_executed", "verdict_detail": "",
                    "value": "", "sql": "", "tokens_prompt": "", "tokens_completion": "",
                    "tokens_reasoning": "", "cost_native": "", "latency_ms": "", "attempts": "1",
                    "error": "model withdrawn (modified case of 2026-12-11)",
                    "nature": "modified case", "_file": FACT})
        attempts[T.G120][case] = [row]
    return attempts


ORIGINAL_LOAD = T.load_attempts


def build_table():
    T.load_attempts = withdrawn_attempts
    T.CONFIGURATIONS = T.CONFIGURATIONS + [{
        "configuration": LINE8, "panel": T.G20 + " + deterministic check",
        "threshold": "1 of 1 + check", "plan": T.same_for_all([T.G20], 1, check=True),
        "note": "Deterministic check = reference query re-executed (reference-td1.csv), no LLM call, "
                "0 token, not priced here; a value it rejects becomes an abstention."}]
    table, calls, _ = T.build()
    for row in table:
        mine = [c for c in calls if c["configuration"] == row["configuration"]]
        n404 = sum(1 for c in mine if "HTTP 404" in c["evidence"])
        n429 = int(row["access_failures"]) - n404
        notes = row["limitations"]
        old = (f"{row['access_failures']} call(s) refused with HTTP 429 (qwen, Groq rate limit) are in "
               "attempts and access_failures, cost 0; the retry is the attempt that votes.")
        new = []
        if n404:
            new.append(f"{n404} call(s) to gpt-oss-120b refused with HTTP 404 (model withdrawn, {FACT}): "
                       "in attempts and access_failures, no token, cost 0; the member keeps its seat "
                       "in n and does not vote.")
            row["nature"] = (row["nature"] + " + " if row["nature"] else "") + "modified case (120b refused)"
        if n429:
            new.append(f"{n429} call(s) refused with HTTP 429 (qwen, Groq rate limit), cost 0; "
                       "the retry is the attempt that votes.")
        row["limitations"] = notes.replace(old, " ".join(new))
        if int(row["known_usage_attempts"]) == 0:   # every call refused: nothing to price, cost 0
            row["api_equivalent_usd_ex_tax"] = row["known_subtotal_usd_ex_tax"] = "0.00000000"
            row["api_equivalent_per_question_usd_ex_tax"] = "0.00000000"
            row["price_date"] = "no priced call (every call refused)"
            row["limitations"] = (f"Every call refused with HTTP 404 (model withdrawn, {FACT}): "
                                  f"{row['attempts']} attempts, {row['access_failures']} access failures, "
                                  "no token, cost 0; no answer on any question.")
        assert int(row["correct"]) + int(row["incorrect"]) + int(row["abstentions"]) == N
    return [{k: str(v) for k, v in row.items()} for row in table]


def key(row):
    return row["configuration"].split(" ")[0]


def decision(row):
    err = int(row["incorrect"]) / N * E
    abst = int(row["abstentions"]) / N * A
    calls = row["api_equivalent_per_question_usd_ex_tax"]
    total = None if calls == "N/A" else float(calls) + err + abst
    return err, abst, total


WHY = {
    "1.": "Does not change: this line never calls the withdrawn model.",
    "2.": "The 20 calls are refused (HTTP 404): 20 access failures, no token, cost 0, no answer on "
          "any question. 20 right answers become 20 questions with no answer.",
    "3.": "Does not change: this line never calls the withdrawn model.",
    "4.": "120b keeps its seat (n = 3, k = 2) and does not vote: an answer needs north and qwen to "
          "agree. Its 20 calls are refused, so coverage loses the 20 priced calls of 120b.",
    "5.": "120b keeps its seat and does not vote: an answer needs 20b and the day model to agree. "
          "They disagree on the five questions where one of them is wrong (C02, C08, C11, C18, C19): "
          "five questions with no answer, and no wrong answer.",
    "6a.": "Rule text unchanged. F2 goes to 120b: refused; the rule says wait for the reset, then the "
           "paid route of the same model, then abstain. No route serves the model, so the four F2 "
           "questions have no answer. The 2-of-3 quorums of F2b and combined lose the vote of 120b.",
    "6b.": "Rule text unchanged. F2: 120b refused, no other route, abstention (same as 6a). The 2-of-3 "
           "and 3-of-5 quorums keep n and k with 120b not voting; the deterministic check stays.",
    "7.": "120b keeps its seat (n = 5, k = 3) and does not vote: three of the four other models must agree.",
}


def main():
    first = {key(r): r for r in T.read_csv(T.OUT_TABLE)}
    table = build_table()
    T.write_csv(OUT_TABLE, T.TABLE_HEADER, table)
    new = {key(r): r for r in table}

    def rwn(r):
        return f"{r['correct']} / {r['incorrect']} / {r['abstentions']}"

    def cov(r):
        return f"{r['costed_attempts']}/{r['known_usage_attempts']}"

    md = []
    w = md.append
    w("# TD 3 - Step 5: the modified case\n")
    w("**The fact** ([`modified-case-en.md`](modified-case-en.md)): this morning the provider withdrew "
      "`openai/gpt-oss-120b`. Every call to it is refused before any answer: HTTP 404, no value, no token.\n")
    w("Everything below is written by one command, from the root of the repository, with no network call:\n")
    w("```\npython td3/build_modified_case.py\n```\n")
    w("It applies the fact to the traces of step 1 with the counting code of step 1 and writes "
      "[`modified-case-table.csv`](modified-case-table.csv) (same columns as the first table). "
      "The first table, [`configuration-table.csv`](configuration-table.csv), is not rewritten.\n")

    w("## 1. The new table\n")
    w("Amounts in USD excluding tax. Real spend is 0 on every line (free plans; a refused call is not billed).\n")
    w("| Configuration | Right / wrong / no answer | Attempts (refused) | Coverage | API equivalent | Per question | Known subtotal |")
    w("|---|---|---:|---:|---:|---:|---:|")
    for r in table:
        w(f"| {r['configuration']} | {rwn(r)} | {r['attempts']} ({r['access_failures']}) | {cov(r)} | "
          f"{r['api_equivalent_usd_ex_tax']} | {r['api_equivalent_per_question_usd_ex_tax']} | "
          f"{r['known_subtotal_usd_ex_tax']} |")
    w("")
    w("- The refused calls are in `attempts` and in `access_failures`, not in `known_usage_attempts`.")
    w("- A line with a model that has no dated price keeps N/A, its coverage and its known subtotal.")
    w("- Line 2: every call is refused, so there is nothing to price: the cost of the calls is 0, with no answer.")
    w(f"- Line 8 is added for this case only: the next model of our recommendation (`gpt-oss-20b`), with the "
      "same deterministic check. It is not in the first table.\n")

    w("## 2. The new decision\n")
    w(f"Same use case (figure shown to a customer), same costs as [`decision.md`](decision.md): "
      f"**{E:.0f} USD per error, {A:.0f} USD per abstention**.\n")
    w("```\ntotal per question = calls per question + (wrong / 20) x "
      f"{E:.0f} + (no answer / 20) x {A:.0f}\n```\n")
    w("| Line of the new table | Right / wrong / no answer | Calls per question | Errors part | Abstentions part | **Total per question** |")
    w("|---|---|---:|---:|---:|---:|")
    for r in table:
        if key(r) == "6a.":
            continue
        err, abst, total = decision(r)
        tot = f"**{total:.8f}**" if total is not None else f"**N/A** (errors + abstentions = {err + abst:.2f})"
        w(f"| {r['configuration']} | {rwn(r)} | {r['api_equivalent_per_question_usd_ex_tax']} | "
          f"{err:.2f} | {abst:.2f} | {tot} |")
    w("")
    r8, r2, r1, r5 = new["8."], new["2."], new["1."], new["5."]
    t8, t2n, t1 = decision(r8)[2], decision(r2)[2], decision(r1)[2]
    t2_first = decision(first["2."])[2]
    w(f"**Recommended: line 8, `openai/gpt-oss-20b` alone with the deterministic check** "
      f"(guard on 0 and recomputation of the age window, `decision.md` section 4).\n")
    w(f"- Total per question: {r8['api_equivalent_per_question_usd_ex_tax']} + "
      f"{r8['abstentions']}/20 x {A:.0f} = **{t8:.8f} USD**.")
    w(f"- On this batch the check rejects the {r8['abstentions']} wrong values of 20b (C02, C08, C11, all "
      f"age questions): {r8['correct']} of 20 right, {r8['incorrect']} of 20 wrong, {r8['abstentions']} of 20 "
      "go to an analyst.")
    w(f"- Line 1 (20b with no check) shows its {r1['incorrect']} wrong figures: {t1:.8f} USD per question. "
      "A customer figure keeps a check.")
    w(f"- Line 2 (our first recommendation) gives no answer any more: {t2n:.8f} USD per question, "
      "every question goes to an analyst.")
    e5, a5, _ = decision(r5)
    w(f"- Line 5 (quorum of the day) has no error but {r5['abstentions']} abstentions ({e5 + a5:.2f} USD) "
      "and a total of N/A; it also needs the day model, which has no endpoint and only replayed traces.\n")
    w("These frequencies are observations of one batch of 20 questions, not error rates.\n")

    w("## 3. The difference explained\n")
    w("| Line | Right / wrong / no answer | Attempts (refused) | Coverage | Cost per question | What changes and why |")
    w("|---|---|---|---|---|---|")
    for k_, why in WHY.items():
        a, b = first[k_], new[k_]

        def ch(x, y):
            return x if x == y else f"{x} &rarr; {y}"
        w(f"| {k_[:-1]} | {ch(rwn(a), rwn(b))} | "
          f"{ch(a['attempts'] + ' (' + a['access_failures'] + ')', b['attempts'] + ' (' + b['access_failures'] + ')')} | "
          f"{ch(cov(a), cov(b))} | "
          f"{ch(a['api_equivalent_per_question_usd_ex_tax'], b['api_equivalent_per_question_usd_ex_tax'])} | {why} |")
    w("")
    w(f"**The recommendation changes**: from line 2 (120b alone + check, {t2_first:.8f} USD per question) "
      f"to line 8 (20b alone + check, {t8:.8f} USD per question).\n")
    w(f"**Cost of the withdrawal for our use case**: {t8:.8f} - {t2_first:.8f} = "
      f"**{t8 - t2_first:.8f} USD per question**. Almost all of it is the "
      f"{r8['abstentions']} questions of 20 that now go to an analyst; the calls themselves get cheaper.\n")
    w("## Check before the commit\n")
    w("- [x] On each line of the new table, right + wrong + no answer = 20, and the cost per question is divided by 20 (asserted by the script).")
    w("- [x] The refused calls are in `attempts` and in `access_failures`, and not in `known_usage_attempts`.")
    w("- [x] A line with a model that has no dated price keeps N/A, its coverage and its known subtotal.")
    w("- [x] The customer use case keeps a deterministic check, for the next model too (line 8).")
    w("- [x] Each figure of the new decision is read in the new table.")

    with open(os.path.join(ROOT, OUT_MD), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(md) + "\n")
    for r in table:
        _, _, total = decision(r)
        print(f"{r['configuration'][:56]:<56} {rwn(r):>12} att {r['attempts']:>3} fail {r['access_failures']:>2} "
              f"cov {cov(r):>6} perQ {r['api_equivalent_per_question_usd_ex_tax']} "
              f"total {'N/A' if total is None else f'{total:.8f}'}")
    print(f"written: {OUT_TABLE}, {OUT_MD}")


if __name__ == "__main__":
    main()
