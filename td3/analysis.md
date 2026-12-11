# TD 3 - Step 3 (pair C): the analysis

Every figure below is printed by one command, from the root of the repository, with no
network call:

```
python td3/analysis.py
```

The script reads `kit-td1/traces-td1.csv` (real TD 1 traces), `td3/traces-day-model.csv`
(replayed traces of the day model) and `td3/day-prices.csv` (prices of 2026-12-02, Groq
console). It recomputes the outcomes and the call costs it uses, so they can be checked
against the configuration table of pair A and the decision of pair B.

Use case taken from `td3/decision.md`: **figure shown to the customer**, cost of an error
E = 200 USD, cost of an abstention A = 2 USD (a person answers by hand). If pair B changes
these two figures, change `USE_CASE_ERROR_USD` and `USE_CASE_ABSTENTION_USD` in
`td3/analysis.py` and re-run.

## Inputs: the configuration table of pair A

The figures below are read in `td3/configuration-table.csv` (pair A, rebuilt by
`python td3/build_configuration_table.py`). `td3/analysis.py` recomputes lines 1 to 5
independently from the traces and finds the same values (tokens, costs, outcomes).

| Line | Configuration | Calls per question (USD, prices of the day) | Right | Wrong | No answer |
|---|---|---:|---:|---:|---:|
| 1 | `openai/gpt-oss-20b` alone | 0.00020013 | 17 of 20 | 3 of 20 (C02, C08, C11) | 0 of 20 |
| 2 | `openai/gpt-oss-120b` alone | 0.00037835 | 20 of 20 | 0 of 20 | 0 of 20 |
| 3 | day model alone (`inclusionai/ling-3.0-flash-sante:free`, replay) | N/A, coverage 0/20 | 18 of 20 | 2 of 20 (C18, C19) | 0 of 20 |
| 4 | 2-of-3 of TD 2 (120b, cohere, qwen) | N/A, coverage 40/60, known subtotal 0.028689 USD | 15 of 20 | 1 of 20 (C09) | 4 of 20 |
| 5 | 2-of-3 of the day (120b, 20b, day model) | N/A, coverage 40/60, known subtotal 0.011570 USD | 20 of 20 | 0 of 20 | 0 of 20 |
| 6a | routing rule, internal dashboard | N/A, coverage 16/32, known subtotal 0.012834 USD | 16 of 20 | 0 of 20 | 4 of 20 |
| 6b | routing rule, figure shown to a customer | N/A, coverage 42/64, known subtotal 0.026010 USD | 17 of 20 | 0 of 20 | 3 of 20 |
| 7 | 3-of-5 of the five TD 1 models | N/A, coverage 60/100, known subtotal 0.032692 USD | 14 of 20 | 1 of 20 (C09) | 5 of 20 |

Line 1: 12,814 input and 5,067 output tokens, at 0.17 / 0.36 USD per million, total
0.004003 USD over 20 questions. Line 2: 12,814 input and 4,702 output tokens, at 0.33 / 0.71
USD per million, total 0.007567 USD. Line 4 matches `reports/td2-vote-decisions.jsonl`
(15 right, 1 wrong, 4 with no answer).

## The tipping point

**Configurations**: line 1, `gpt-oss-20b` alone, and line 2, `gpt-oss-120b` alone. They are
the only two lines whose call cost is fully known (coverage 20/20). Lines 3, 4 and 5 call a
model with no paid route of the exact same model, so their total is N/A and no tipping point
on the price can be written for them.

**Number that moves**: E, the cost of one wrong answer. The prices of the day and the
frequencies stay fixed. Neither line has questions with no answer, so A does not enter.

**Equation** (equal total costs per question):

```
0.00020013 + 3/20 x E = 0.00037835 + 0/20 x E
3/20 x E = 0.00017823
E* = 0.00017823 x 20 / 3 = 0.00119 USD per error
```

**Reading**: under 0.00119 USD per error, `gpt-oss-20b` alone is cheaper; above it,
`gpt-oss-120b` alone is cheaper. Our use case costs 200 USD per error, about 168,000 times
the tipping point: on this batch, the error term decides, not the price of the calls.

Second view, with E = 200 USD fixed and the price of the 120b calls moving: `gpt-oss-120b`
alone stays cheaper than `gpt-oss-20b` alone while its calls cost less than
0.00020013 + 3/20 x 200 = 30.0002 USD per question, which is about 79,000 times the price of
the day.

Third view, with E = 200 USD fixed and the frequency of wrong answers of `gpt-oss-20b`
moving: `gpt-oss-20b` alone would be cheaper only below 0.00017823 / 200 = 0.00000089 wrong
answers per question (about 1 in 1.1 million). Measured: 3 of 20.

## The uncertainty

The decision uses the frequency of wrong answers of the recommended configuration: 0 of 20
for `gpt-oss-120b` alone, and also 0 of 20 for the 2-of-3 quorum of the day (line 5) and the
customer routing rule (line 6b), the candidates for a figure shown to a customer. A frequency
over twenty questions is not the true rate. Wilson 95 % interval, n = 20, z = 1.96:

| Configuration | Wrong | Observed | 95 % interval |
|---|---:|---:|---|
| `gpt-oss-120b` alone (line 2), quorum of the day (line 5), routing rules (lines 6a, 6b) | 0 of 20 | 0 % | 0 % to 16.1 % |
| quorums of TD 2 (line 4) and 3-of-5 (line 7) | 1 of 20 | 5 % | 0.9 % to 23.6 % |
| day model alone (line 3) | 2 of 20 | 10 % | 2.8 % to 30.1 % |
| `gpt-oss-20b` alone (line 1) | 3 of 20 | 15 % | 5.2 % to 36.0 % |

Zero wrong answers is written "0 % to 16.1 %", not "no error". The rule of three gives the
same order: with 0 wrong answers on n = 20, the real rate can reach about 3 / 20 = 15 %.
Writing "below 1 %" would need about 300 verified questions with no wrong answer
(Lecture 3, slide 60).

**The decision read again at the upper bound.** At 16.1 % wrong answers, the error part of
`gpt-oss-120b` alone is 0.161 x 200 = 32.2 USD per question, and its total is
0.00037835 + 32.2 = 32.23 USD per question, against 0.000378 USD at the observed rate.
At that bound it costs more than `gpt-oss-20b` alone at its observed rate (30.0002 USD per
question). The two intervals overlap (0 % to 16.1 % against 5.2 % to 36.0 %): twenty
questions do not prove that one model is wrong less often than the other in general.

What holds at both ends of the interval: the calls cost less than 0.0004 USD per question
and the possible errors cost up to 32 USD per question. The recommendation therefore cannot
rest on one model alone. It holds only with a check that catches a wrong figure before the
customer sees it: the quorum, or the deterministic check of the routing rule (reference
query re-executed on age questions), as `td3/decision.md` requires for a figure shown to a
customer.

## The limits

- The twenty questions are not independent and are not drawn from real traffic: they share
  one database, one schema and one prompt template, and they are grouped in five families (period,
  age on a date, age at the order, product list, combined). Several questions are variants
  of the same age filter (C02, C08 to C11, C15 to C19).
- The reference values exist only on this test bench (`kit-td1/reference-td1.csv`). In
  production a new question has no reference: the right / wrong counts cannot be measured
  there, only agreement between models or a deterministic check. The control we propose in
  production: each week, draw answers at random from the real traffic, verify them with an
  exact query or by a person, count the wrong answers per model version and report the rate
  with its 95 % interval (Lecture 3, slide 61).
- The lines of the day model are replayed (`nature = replay`, run of 2026-09-25): their
  tokens are the counters of that run, not a consumption of the day.
- Twenty questions give no general error rate, no permanent ranking of the models and no
  error bound guaranteed by a quorum: on C09 two members of the TD 2 panel agreed on the
  same wrong value (0).
- The cost of an error (200 USD) and of an abstention (2 USD) are assumptions of the
  exercise, not figures given by a business.
- The configurations with a free model (lines 3, 4, 5) have no API-equivalent total: their
  known subtotal is not the cost of the configuration and is not projected over a year.
- The tipping point compares two single models only; the quorums cannot be placed on it
  while their call cost is N/A.
