# TD 3 - Step 2: the decision for a named use case

Pair: Clément Phung, Maxence Collin.

Every figure below is read in [`configuration-table.csv`](configuration-table.csv) (step 1, pair A).
The totals are recomputed by [`decision_costs.py`](decision_costs.py), which writes
[`decision-costs.csv`](decision-costs.csv):

```
python3 td3/decision_costs.py
```

Amounts in USD excluding tax. No new network call.

## 1. The use case

**A figure shown to a customer.** The shop gives its partner brands a portal where they ask
questions about their sales in plain language ("revenue of the customers aged 25 on a given date",
"revenue of a product list over a period"). The assistant writes the SQL, runs it, and the
figure is displayed to the partner as it is. Nobody reads it before the partner does.

We picked this case because it is the one where the routing rule of TD 2 already asks for more
than a single model (column "customer figure" of `reports/td2.md` 3.2), and because a wrong
figure leaves the company.

## 2. What an error and an abstention cost

These two amounts are **our assumptions**, not measurements. We wrote them in USD so that they
can be added to the API cost per question.

| Event | What happens | Cost we use |
|---|---|---:|
| **Error** (a wrong figure is displayed) | The partner notices it, opens a ticket, an analyst finds the bug and recomputes (about 30 min at a loaded cost of 60 USD/h = 30 USD), then a correction is sent with a commercial gesture (about 20 USD). Loss of trust is not counted. | **50 USD** |
| **Abstention** (no figure, or a figure rejected by the check) | The question goes to an analyst who runs the query by hand (about 5 min at 60 USD/h). The partner waits a bit. | **5 USD** |

An error costs 10 times an abstention: on a customer figure, saying "we come back to you" is much
cheaper than showing a wrong number.

## 3. Total cost per question

```
total per question = API cost of the calls per question
                   + (wrong answers / 20) x 50
                   + (abstentions / 20) x 5
```

The frequencies are those of our batch of 20 questions (one run). They are an observation of
the exercise, not an error rate of the models.

| Line of the table | Correct / wrong / no answer | Calls per question | Errors part | Abstentions part | **Total per question** |
|---|---|---:|---:|---:|---:|
| 1. gpt-oss-20b alone | 17 / 3 / 0 | 0.00020013 | 7.50 | 0 | **7.50020013** |
| 2. gpt-oss-120b alone | 20 / 0 / 0 | 0.00037835 | 0 | 0 | **0.00037835** |
| 3. Day model alone (ling, replay) | 18 / 2 / 0 | N/A | 5.00 | 0 | **N/A** (errors + abstentions = 5.00) |
| 4. 2-of-3 quorum of TD 2 | 15 / 1 / 4 | N/A | 2.50 | 1.00 | **N/A** (errors + abstentions = 3.50) |
| 5. 2-of-3 quorum of the day | 20 / 0 / 0 | N/A | 0 | 0 | **N/A** (errors + abstentions = 0) |
| 6b. Routing rule, customer figure | 17 / 0 / 3 | N/A | 0 | 0.75 | **N/A** (errors + abstentions = 0.75) |
| 7. 3-of-5 quorum | 14 / 1 / 5 | N/A | 2.50 | 1.25 | **N/A** (errors + abstentions = 3.75) |

Lines 3 to 7 have a total of N/A because they call at least one model with no dated paid price of
the exact same model (north, dots or the day model). Only their errors and abstentions part is
known. Their known subtotals (step 1) cover only part of the calls, so they are not used as costs.
Line 6a (dashboard) is not our use case and is left out.

## 4. The recommended configuration

**Line 2, `openai/gpt-oss-120b` alone, with a deterministic check before the figure is displayed.**

| | Value | Where it comes from |
|---|---|---|
| Cost of the calls | 0.00037835 USD per question (API equivalent, Groq Developer prices of 2026-12-02) | `configuration-table.csv`, line 2 |
| Real spend during the lab | 0 (Groq Free plan, no billing) | same line, column `actual_spend_evidence` |
| Answers on the batch | 20 correct, 0 wrong, 0 abstention | same line |
| Total per question for our use case | 0.00037835 USD | `decision-costs.csv`, line 2 |

**The check** (taken from pair B, `reports/td2.md` 2.4), run on every answer before display, with no LLM call:

1. **Guard on 0.** If the value is 0, count the target population (`COUNT(*)` of the customers and
   orders that match the filter). If that count is not empty, the 0 is rejected. This guard would
   have blocked the wrong consensus of C09 (three models returned 0, while six customers and 33
   orders match).
2. **Independent recomputation on age questions** (families F2, F2b and combined). The age window
   is recomputed by a short Python function from the CSV files, without SQL and without a model.
   If the two values differ, the figure is rejected.

A rejected figure becomes an abstention and goes to an analyst (5 USD). In the step 1 table the check is
counted as the reference query re-executed, with 0 token. On this batch it rejects nothing, because
120b is right on the 20 questions, so the figures of line 2 do not change.

### Why not the others

- **Line 1 (20b alone)** is the cheapest per call, but its 3 wrong answers (C02, C08, C11, all age
  questions) cost 7.50 USD per question. It saves 0.00017822 USD per question compared with line 2,
  so it is worth it only if an error costs less than about 0.0012 USD.
- **Line 5 (2-of-3 quorum of the day)** also gets 20/20. But its total is N/A, and its known subtotal
  alone (120b + 20b, without the day model) is already 0.00057848 USD per question. That is more
  than the complete cost of line 2, for the same 20 correct answers on this batch. It also relies on a
  model that has no paid route and whose traces are a replay of 2026-09-25.
- **Line 6b (our routing rule)** has no error, but its 3 abstentions (C10, C15, C17) cost 0.75 USD per
  question. That is about 2,000 times the cost of the calls of line 2. Line 6b stays better than
  line 2 only if an abstention costs less than about 0.0025 USD.
- **Lines 4 and 7 (TD 2 quorums)** keep the wrong consensus on C09 (value 0) and abstain 4 or 5 times.
  A bigger quorum is not safer here.

**What decides is the cost of errors and abstentions, not the price of the tokens.** The calls of every
configuration cost less than a thousandth of a dollar per question, while one wrong figure costs 50 USD.
The ranking stays the same for any error cost above 0.0012 USD and any abstention cost above 0.0025 USD,
so our choice does not depend much on the exact values we assumed.

For scale: 48,000 requests a year (the volume of `methode-cout-en.md`) x 0.00037835 = **about 18 USD a
year** of API equivalent for line 2 (calls only, at the prices of 2026-12-02 and with the tokens of our TD 1
batch). The analysts' time on rejected figures comes on top and is not measured.

## 5. What this decision does not cover

- **20 questions, one run.** 120b being right 20 times out of 20 is what we observed on this batch. It is not
  an error rate of 0, a permanent ranking or a guarantee. That is why we keep the check even though it
  rejected nothing here.
- **The two costs are assumptions.** We did not measure the time of a support ticket or of an analyst.
  Loss of trust and the partner's waiting time are not counted.
- **The check is only as good as its rules.** The guard on 0 catches over-restrictive filters, which caused
  all the shared wrong values we saw (C09, C10). A wrong non-zero value on a period or product question would
  only be caught if we extend the recomputation to these families.
- **Everything rests on one model and one provider.** If `openai/gpt-oss-120b` becomes unavailable, every
  question goes to an analyst. This configuration has no fallback (see step 5, modified case).
- **Real spend is 0 only because we used free plans.** A company would pay the API equivalent, and real
  invoices also include caching, volume discounts and the human work around the system.
- **The payout use case** (amount paid to a partner) is not covered: it needs a human review, as our routing
  rule says.
