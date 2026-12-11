import csv
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

HERE = Path(__file__).resolve().parent
ERROR_COST = 50.0
ABSTENTION_COST = 5.0
LINES = ["1.", "2.", "3.", "4.", "5.", "6b.", "7."]


def fmt(x):
    return "N/A" if x is None else str(Decimal(repr(x)).quantize(Decimal("0.00000001"), ROUND_HALF_UP))


def main():
    rows = list(csv.DictReader(open(HERE / "configuration-table.csv", encoding="utf-8")))
    out = []
    for r in rows:
        if not any(r["configuration"].startswith(p) for p in LINES):
            continue
        n = int(r["questions_submitted"])
        wrong, abst = int(r["incorrect"]), int(r["abstentions"])
        assert int(r["correct"]) + wrong + abst == n
        calls = r["api_equivalent_per_question_usd_ex_tax"]
        calls = None if calls == "N/A" else float(calls)
        err_part = wrong / n * ERROR_COST
        abst_part = abst / n * ABSTENTION_COST
        total = None if calls is None else calls + err_part + abst_part
        out.append({
            "configuration": r["configuration"],
            "correct": r["correct"],
            "incorrect": wrong,
            "abstentions": abst,
            "calls_per_question_usd": fmt(calls),
            "errors_per_question_usd": fmt(err_part),
            "abstentions_per_question_usd": fmt(abst_part),
            "errors_plus_abstentions_usd": fmt(err_part + abst_part),
            "total_per_question_usd": fmt(total),
            "known_subtotal_per_question_usd": fmt(float(r["known_subtotal_usd_ex_tax"]) / n)
            if r["known_subtotal_usd_ex_tax"] != "N/A" else "N/A",
        })
    with open(HERE / "decision-costs.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0]))
        w.writeheader()
        w.writerows(out)
    for o in out:
        print(f'{o["configuration"][:45]:45} errors+abst={o["errors_plus_abstentions_usd"]:>11} total={o["total_per_question_usd"]}')


if __name__ == "__main__":
    main()
