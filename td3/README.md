# TD 3 - Quantifying and deciding (11 December 2026)

## Where each file is

| File | Content | Step |
|---|---|---|
| [`day-prices.csv`](day-prices.csv) | Dated prices of the paid routes, as received at 13:30 | data of the day |
| [`traces-day-model.csv`](traces-day-model.csv), [`traces-day-model.jsonl`](traces-day-model.jsonl) | Traces of the model of the day `inclusionai/ling-3.0-flash-sante:free`, nature `replay`, as received | data of the day |
| [`modified-case-en.md`](modified-case-en.md) | Modified case of the day, as received | data of the day (step 5) |
| [`build_configuration_table.py`](build_configuration_table.py) | The file that computes the configuration table | step 1 |
| [`configuration-table.csv`](configuration-table.csv) | **The configuration table**, one line per configuration (template `configuration-comparison-en.csv`) | step 1 |
| [`configuration-cost-per-call.csv`](configuration-cost-per-call.csv) | One line per configuration and attempt: tokens, price, date, source, cost, trace line | step 1 |
| [`decision.md`](decision.md) | Step 2: use case (figure shown to a customer), cost of an error and of an abstention, total cost per question, recommended configuration and its check | step 2 |
| [`decision_costs.py`](decision_costs.py), [`decision-costs.csv`](decision-costs.csv) | Recomputes the total cost per question of step 2 from `configuration-table.csv` | step 2 |
| [`slides.html`](slides.html), [`slides.pdf`](slides.pdf) | **The three slides**: models compared, quorum and wrong consensus, recommended configuration | slides |
| [`build_slides.py`](build_slides.py) | Builds the slides from the traces, the configuration table and the decision costs (`python td3/build_slides.py --pdf`); stops if a figure disagrees with those files | slides |
| [`analysis.md`](analysis.md), [`analysis.py`](analysis.py) | Tipping point, Wilson interval, limits (`python td3/analysis.py`) | step 3 |
| [`modified-case.md`](modified-case.md), [`modified-case-table.csv`](modified-case-table.csv), [`build_modified_case.py`](build_modified_case.py) | Modified case (120b withdrawn): new table, new decision, difference line by line (`python td3/build_modified_case.py`) | step 5 |
| [`slide3-sources.md`](slide3-sources.md) | Each figure of slide 3 with its proof and its inputs (written by `build_slides.py`) | step 6 |
| [`oral-script.md`](oral-script.md) | Text of the oral, slide by slide (in French) | oral |
| Other files expected by the assignment | `review-A.md`, `review-B.md`, `review-C.md` (step 4) | to be added |

Source traces outside this folder: [`../kit-td1/traces-td1.csv`](../kit-td1/traces-td1.csv) (our TD 1 batch,
105 attempts, `real`, 2026-10-21), [`../kit-td1/reference-td1.csv`](../kit-td1/reference-td1.csv) and
[`../reports/td2-vote-decisions.jsonl`](../reports/td2-vote-decisions.jsonl) (cross-check of the vote).

## Rebuild the table

From the root of the repository, with Python 3.10 or later and the standard library only (no key, no network call):

```
python3 td3/build_configuration_table.py
```

(On Windows: `python td3\build_configuration_table.py`.) The script rewrites `td3/configuration-table.csv`
and `td3/configuration-cost-per-call.csv`, prints one summary line per configuration, and checks that the
two quorum lines reproduce the TD 2 vote decisions. Expected last line:
`cross-check with TD 2 vote decisions: 20/20 identical on both quorums`.

## Step 1 - The configuration table

Pair A: Thanh Son Potherat, Titouan Ducourau.

### Prices used (the prices of the day, not those of 5 October)

| Model | Paid route of the exact same model | Input USD/M | Output USD/M | Date | Source | Kit price of 05/10/2026 |
|---|---|---:|---:|---|---|---|
| `openai/gpt-oss-120b` | Groq Developer | 0.33 | 0.71 | 2026-12-02 | https://console.groq.com/docs/models | 0.15 / 0.60, **updated** |
| `openai/gpt-oss-20b` | Groq Developer | 0.17 | 0.36 | 2026-12-02 | https://console.groq.com/docs/models | 0.075 / 0.30, **updated** |
| `qwen/qwen3.8-27b` | Groq Developer | 0.80 | 4.00 | 2026-12-02 | https://console.groq.com/docs/models | unchanged |
| `cohere/north-mini-code:free` | none documented | N/A | N/A | 2026-10-14 | kit, `methode-cout-en.md` step 2 | N/A |
| `dots-studio/dots-3-note-preview:free` | none documented | N/A | N/A | 2026-10-14 | kit, `methode-cout-en.md` step 2 | N/A |
| `inclusionai/ling-3.0-flash-sante:free` (day model) | none: no endpoint serves this model | N/A | N/A | 2026-12-02 | https://openrouter.ai/api/v1/models/inclusionai/ling-3.0-flash-sante/endpoints | - |

With the prices of 5 October, line 2 would cost 0.00474330 USD instead of 0.00756704 USD: that table would be wrong.

### The table

Amounts in USD excluding tax. API equivalent and real spend are two separate quantities, never added.
Coverage = `costed_attempts` / `known_usage_attempts`. Full columns in [`configuration-table.csv`](configuration-table.csv).

| Configuration | Nature | Correct / incorrect / no answer | Attempts (refused) | Coverage | Input / output tokens | API equivalent | Per question | Known subtotal | Real spend |
|---|---|---|---:|---:|---|---:|---:|---|---:|
| 1. `gpt-oss-20b` alone | real | 17 / 3 / 0 | 20 (0) | 20/20 | 12,814 / 5,067 | 0.00400250 | 0.00020013 | 0.00400250 | 0 |
| 2. `gpt-oss-120b` alone | real | 20 / 0 / 0 | 20 (0) | 20/20 | 12,814 / 4,702 | 0.00756704 | 0.00037835 | 0.00756704 | 0 |
| 3. Day model alone | replay | 18 / 2 / 0 | 20 (0) | 0/20 | 12,958 / 2,527 | N/A | N/A | N/A (no call costed) | 0 |
| 4. 2-of-3 quorum of TD 2 (120b, north, qwen) | real | 15 / 1 / 4 | 65 (5) | 40/60 | 36,606 / 10,256 | N/A | N/A | 0.02868944 (120b + qwen only) | 0 |
| 5. 2-of-3 quorum of the day (120b, 20b, day model) | real + replay | 20 / 0 / 0 | 60 (0) | 40/60 | 38,586 / 12,296 | N/A | N/A | 0.01156954 (120b + 20b only) | 0 |
| 6a. TD 2 routing rule, internal dashboard | real | 16 / 0 / 4 | 36 (4) | 16/32 | 19,268 / 6,758 | N/A | N/A | 0.01283382 (120b + qwen only) | 0 |
| 6b. TD 2 routing rule, figure shown to a customer | real | 17 / 0 / 3 | 69 (5) | 42/64 | 39,470 / 12,255 | N/A | N/A | 0.02601006 (120b + 20b + qwen only) | 0 |
| 7. 3-of-5 quorum of the five TD 1 models (optional) | real | 14 / 1 / 5 | 105 (5) | 60/100 | 61,278 / 18,575 | N/A | N/A | 0.03269194 (120b + 20b + qwen only) | 0 |

A known subtotal is not the cost of its configuration: it leaves out the calls of the models without a
dated paid price (north, dots, day model), and must not be projected as the full cost.

### One call computed by hand

Question **C01**, model **`openai/gpt-oss-120b`** (Groq), trace line `groq:openai/gpt-oss-120b:C01`, attempt 1,
in `kit-td1/traces-td1.csv` (2026-10-21, HTTP 200, verdict correct).

- Input tokens: `tokens_prompt` = **638**.
- Output tokens: `tokens_completion` = **102**. The 20 `tokens_reasoning` are already inside it on Groq; they are not added.
- Prices of the day, Groq Developer, 2026-12-02: **0.33** USD/M input, **0.71** USD/M output.

```
(638 x 0.33 + 102 x 0.71) / 1,000,000 = (210.54 + 72.42) / 1,000,000 = 0.00028296 USD excl. tax
```

The script gives the same value (`configuration-cost-per-call.csv`, line `2. gpt-oss-120b alone,C01`).
Real spend of this call: 0, from the Groq Free plan used without billing (see below); the raw `cost_native` field stays empty.

### Counting rules applied

- **Attempts**: every call, retries included, every member of a quorum, every model the rule calls. qwen was
  refused with HTTP 429 (Groq rate limit, `on_demand` tier) on its first attempt of C16 to C20: these 5 calls are in
  `attempts` and `access_failures`, have no token and cost 0; the retry is the attempt that votes.
- **Outcome of a question**: last attempt of each member; a member without a value (north `sql_invalid` on C02)
  keeps its seat in n and casts no vote; consensus only when a value reaches k (same contract as
  `vote_k_sur_n` of TD 2). No consensus = no answer (abstention). The two quorum lines reproduce the
  TD 2 decisions 20/20.
- **Real spend**: Groq returns no native cost; 0 is taken from the plan, Groq Free with no billing, on
  each member's account (`kit-td1/five-model-summary-en.csv`, column `access_used`, 2026-10-21;
  `kit-td1/modeles-autorises.json`, `plan_requis`). OpenRouter `:free` routes: `cost_native` = 0 in the trace.
  Day model: `cost_native` = 0 of its original run (2026-09-25).
- **Replay**: the day-model lines keep the counters of their run of 2026-09-25; they are not consumption of the day.
- **`elapsed_seconds`**: sum of the latencies of every attempt (calls taken as sequential); members of a quorum
  called in parallel would take less time.

### Choices to check in the cross-review

1. **Routing rule (lines 6a, 6b).** The rule of `reports/td2.md` 3.2 depends on the use, so it is costed for two
   uses. Dashboard: F1, F3 → north alone; F2 → 120b + deterministic check; F2b, combined → 2-of-3 quorum.
   Customer figure: F1, F3 → 2-of-3 quorum; F2 → 120b + deterministic check; F2b, combined → 3-of-5 quorum +
   deterministic check. The rule does not name its 2-of-3 panel: the TD 2 fixed panel (120b, north, qwen) is
   assumed, as in the TD 2 cross-review (point 2). The payout use (reference query + human review) is not
   costed: its cost is human work, outside the method.
2. **Deterministic check** = reference query re-executed (`reference-td1.csv`): no LLM call, 0 token, not
   priced. A value it rejects would become an abstention. On this batch it rejects nothing: 120b is right on
   the four F2 questions and the 3-of-5 consensus values on F2b and combined questions are right.
3. **Optional line 7** (3-of-5 quorum) is added because our TD 1 traces have all five models.

### What the table shows, figure by figure (this batch of 20 questions only)

- Only lines 1 and 2 have a complete API equivalent: 20b alone costs 0.00020013 USD per question for 17 correct
  answers and 3 wrong (C02, C08, C11, all age questions); 120b alone costs 0.00037835 USD per question for 20 correct.
- Every configuration that includes a free OpenRouter model (north, dots, day model) has a total of N/A: no
  paid route of the exact same model is documented, and its price is not borrowed from another model.
- The 2-of-3 quorum of the day answers 20 out of 20 correctly: the day model joins 120b on C02, C08 and C11 where
  20b is wrong, and 120b + 20b outvote it on C18 and C19 where it is wrong. The 2-of-3 quorum of TD 2 keeps
  its wrong consensus on C09 (value 0).
- These are observations of one batch of 20 questions. They give no general error rate, no permanent
  ranking and no error bound guaranteed by a quorum.
