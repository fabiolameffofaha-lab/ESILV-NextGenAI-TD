# TD 3 - Step 3 (pair C): the analysis

All the figures in this file come out of one script, run from the root of the repo (no key,
no network):

```
python td3/analysis.py
```

It reads the TD 1 traces (`kit-td1/traces-td1.csv`), the replayed traces of the day model
(`td3/traces-day-model.csv`) and the prices of the day (`td3/day-prices.csv`, Groq console,
2026-12-02). We recompute the outcomes and the call costs ourselves instead of copying them,
so this also works as a check of the table of pair A.

We use the use case of pair B (`td3/decision.md`): a **figure shown to a customer**, with
**50 USD per error** and **5 USD per abstention**. Both amounts are their assumptions, see
section 2 of `decision.md`. If they change, update the two constants at the top of
`td3/analysis.py` and run it again.

## What we start from

The table of pair A is `td3/configuration-table.csv` (rebuilt with
`python td3/build_configuration_table.py`). Our script gets exactly the same tokens, costs and
outcomes on lines 1 to 5.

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

For the record: line 1 is 12,814 input + 5,067 output tokens at 0.17 / 0.36 USD per million,
so 0.004003 USD for the 20 questions. Line 2 is 12,814 + 4,702 tokens at 0.33 / 0.71, so
0.007567 USD. Our line 4 gives 15 / 1 / 4, same as `reports/td2-vote-decisions.jsonl`.

## The tipping point

We compare **line 1 (20b alone)** and **line 2 (120b alone)**. They are the only two lines
where we know the full cost of the calls. Every other line calls at least one free model with
no paid route, so its total is N/A and we can't put it in an equation on cost.

The number we let move is **E, the cost of one error**. Prices and frequencies stay as
measured. Neither line has an abstention, so the 5 USD of an abstention drops out.

```
0.00020013 + 3/20 x E = 0.00037835 + 0/20 x E
3/20 x E = 0.00017823
E* = 0.00017823 x 20 / 3 = 0.00119 USD per error
```

So if an error costs less than 0.00119 USD, 20b alone is the cheaper option. Above that, 120b
alone wins. In our use case an error costs 50 USD, roughly 42,000 times more than E*, so we
are very far on the 120b side. Basically the price of the tokens doesn't matter here, the
errors do. Pair B gets the same threshold in `decision.md` ("about 0.0012 USD").

Two other ways to look at it, with E = 50 USD fixed:

- If the price of the 120b calls moves: 120b alone stays cheaper as long as its calls cost
  less than 0.00020013 + 3/20 x 50 = 7.5002 USD per question. Today it's 0.00037835, so the
  price would have to go up about 20,000 times.
- If the error rate of 20b moves: 20b alone would only be worth it below
  0.00017823 / 50 = 0.0000036 wrong answers per question, about 1 in 280,000. We measured 3 of 20.

## The uncertainty

The recommended configuration (line 2, 120b + deterministic check) got **0 wrong answers out
of 20**. That doesn't mean 120b never makes mistakes, it means we didn't see one on these 20
questions. Wilson 95 % interval, n = 20, z = 1.96:

| Configuration | Wrong | Observed | 95 % interval |
|---|---:|---:|---|
| 120b alone (line 2), quorum of the day (line 5), routing rules (6a, 6b) | 0 of 20 | 0 % | 0 % to 16.1 % |
| TD 2 quorum (line 4), 3-of-5 (line 7) | 1 of 20 | 5 % | 0.9 % to 23.6 % |
| day model alone (line 3) | 2 of 20 | 10 % | 2.8 % to 30.1 % |
| 20b alone (line 1) | 3 of 20 | 15 % | 5.2 % to 36.0 % |

So we write "0 % to 16.1 %", not "no error". The rule of three says about the same: 0 errors
on 20 questions means the real rate could still be around 3 / 20 = 15 %. To be able to say
"below 1 %" we'd need around 300 checked questions without a single error (Lecture 3,
slide 60).

**What happens to the decision at the upper bound.** If 120b were actually wrong 16.1 % of the
time, its errors would cost 0.161 x 50 = 8.06 USD per question, plus 0.00037835 for the calls.
That's more than 20b alone at its observed rate (7.5002 USD per question). And the two
intervals overlap (0 % to 16.1 % for 120b, 5.2 % to 36.0 % for 20b), so honestly 20 questions
are not enough to prove that 120b is wrong less often than 20b in general.

What does hold whatever the real rate is: the calls cost less than 0.0004 USD per question,
while the errors could cost up to about 8 USD per question. That's why pair B doesn't
recommend 120b on its own but **120b with a deterministic check** before the figure is shown
(guard on 0 and recomputation of the age window, `decision.md` section 4). A figure the check
rejects becomes an abstention at 5 USD instead of an error at 50 USD. On this batch the check
rejects nothing, so the figures of line 2 stay the same, but it is what protects us if the
real error rate is closer to the top of the interval.

## The limits

- **The 20 questions are not independent and don't come from real traffic.** They all use the
  same database, the same schema and the same prompt template, and they are built in five
  families (period, age on a date, age at the order, product list, combined). A lot of them
  are variations of the same age filter (C02, C08 to C11, C15 to C19).
- **The reference values only exist on this test bench** (`kit-td1/reference-td1.csv`). In
  production a new question has no reference, so we can't count right and wrong answers
  directly, only see if models agree or if a deterministic check passes. What we would do in
  production: every week, pick answers at random from the real traffic, check them with an
  exact query or by a person, count the errors per model version and report the rate with its
  95 % interval (Lecture 3, slide 61).
- **The day model lines are a replay** (`nature = replay`, run of 2026-09-25). Their tokens are
  the counters of that run, not something consumed today.
- **20 questions don't give a general error rate**, a permanent ranking of the models or an
  error bound guaranteed by a quorum. On C09 two members of the TD 2 panel agreed on the same
  wrong value (0), so a quorum can be wrong together.
- **50 USD and 5 USD are assumptions** of pair B, not figures from a real business.
- **Lines 3 to 7 have no complete cost.** Their known subtotal leaves out the free models, so
  it is not the cost of the configuration and shouldn't be projected over a year.
- **The tipping point only compares two single models.** We can't place the quorums on it as
  long as their call cost is N/A.
