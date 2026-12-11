# TD 1 report - comparing models on the same questions

Session of 21 October 2026. Every model row is `real`: no replay, no simulation.
Written up on 11 December 2026 from the sub-group's TD 1 files as committed on 21 October 2026
(last TD 1 commit `afb45e4`). Every figure below can be read in those files.

## Work done

- **Environment.** The `check_access.py` output is kept in [`td1/ready-for-td1.txt`](../td1/ready-for-td1.txt):
  - Python 3.14.8;
  - database hash identical to `manifest.json` (seed 20260925; 5 products, 59 customers, 397 order lines);
  - the 5 authorised models answer OK.
- **References.** [`td1/reference-td1.csv`](../td1/reference-td1.csv) holds 20 SQLite queries.
  - Each query returns one row and one column `revenue_cents` and runs read-only on `data/boutique.sqlite`.
  - The questions were shared among the members (see contributions). No value comes from a model.
  - Independent check: [`td1/check_ref.py`](../td1/check_ref.py) recomputes C01 to C03 in pure Python
    from the three CSV files and gets the same values.
  - C09 was re-checked independently in TD 2 (pure-Python age computation and delta query: 487 980; see
    [`td2.md`](td2.md), section 2.4).
- **Base batch.** 100 cells: 60 Groq and 40 OpenRouter, one model per member.
  - Run with `skeleton-multi-llm-en.py --run` on 2026-10-21 between 13:21 and 13:55 UTC.
  - Temperature 0, at most one retry per cell.
  - Each member used their own account; C and E used two distinct OpenRouter accounts.

  | Role | Model | Member | Source files | Attempts |
  |---|---|---|---|---:|
  | A | `groq:openai/gpt-oss-120b` | Thanh Son Potherat | `traces-A.csv`, `state-A.jsonl` | 20 |
  | B | `groq:openai/gpt-oss-20b` | Raphael Kaufmann | `traces-B.csv`, `state-B.jsonl` | 20 |
  | C | `openrouter:cohere/north-mini-code:free` | Deborah Mosseri | `traces-C.csv`, `state-C.jsonl` | 20 |
  | D | `groq:qwen/qwen3.8-27b` | Clément Phung | `traces-D.csv`, `state-D.jsonl` | 25 (20 + 5 retries) |
  | E | `openrouter:dots-studio/dots-3-note-preview:free` | MaxouSpirou | `traces-E.csv`, `state-E.jsonl` | 20 |

- **Merged traces.** [`td1/traces-td1.csv`](../td1/traces-td1.csv) and `traces-td1.jsonl` hold
  **105 attempts, all kept**, one line per call.
- **Summaries.**
  - [`model-question-comparison-en.csv`](../td1/model-question-comparison-en.csv): 100 final rows, final status
    taken from the last attempt, one explanation per cell.
  - [`five-model-summary-en.csv`](../td1/five-model-summary-en.csv): one sheet per model.
  - The pivot view [`pivot-models-questions-td1.md`](../td1/pivot-models-questions-td1.md).

## The prompt, as used

- The prompt is the `SYSTEM_PROMPT` and `USER_PROMPT_TEMPLATE` of section 1 of
  [`td1/skeleton-multi-llm-en.py`](../td1/skeleton-multi-llm-en.py), **unchanged** from the kit.
- It is the same for every model. Each trace line carries the hash `sha256(system + "\n" + user)`.
- Check on the 105 lines: **one fingerprint per question**, identical across the five models. For example, C16 has
  `ebc89bbcb01e…6bca7`.

## Results

Final verdict per cell (last attempt), 20 questions per model.

| Model | Correct | Wrong value | Invalid SQL | Access failures | Attempts | Median latency | Input / output tokens |
|---|---:|---|---|---|---:|---:|---|
| groq `gpt-oss-120b` | **20/20** | none | none | none | 20 | 0.9 s | 12,814 / 4,702 |
| groq `gpt-oss-20b` | 17/20 | C02, C08, C11 | none | none | 20 | 0.7 s | 12,814 / 5,067 |
| groq `qwen3.8-27b` | 15/20 | C09, C10, C15, C17, C19 | none | 5 × HTTP 429, first attempt of C16 to C20, all retried | 25 | 0.5 s | 12,598 / 2,761 |
| openrouter `north-mini-code:free` | 12/20 | C08, C09, C10, C15, C16, C17, C19 | C02 | none | 20 | 2.2 s | 11,194 / 2,793 |
| openrouter `dots-3-note-preview:free` | 12/20 | C02, C08, C09, C10, C15, C16, C17, C18 | none | none | 20 | 3.0 s | 11,858 / 3,252 |

Results by question family, as correct / cases:

| Model | F1 period (6) | F2 age on a date (4) | F2b age at the order (1) | F3 product list (4) | Combined (5) |
|---|---|---|---|---|---|
| gpt-oss-120b | 6/6 | 4/4 | 1/1 | 4/4 | 5/5 |
| gpt-oss-20b | 6/6 | 1/4 | 1/1 | 4/4 | 5/5 |
| qwen3.8-27b | 6/6 | 3/4 | 0/1 | 4/4 | 2/5 |
| north-mini-code:free | 6/6 | 1/4 | 0/1 | 4/4 | 1/5 |
| dots-3-note-preview:free | 6/6 | 1/4 | 0/1 | 4/4 | 1/5 |

The families are F1 = C01, C04 to C07, C20; F2 = C02, C08, C09, C11; F2b = C10; F3 = C03, C12 to C14;
combined = C15 to C19.

- Correct answers per question: 5/5 on C01, C03 to C07, C12 to C14 and C20; 4/5 on C11 and C18;
  3/5 on C16 and C19; 2/5 on C02, C08, C09, C10, C15 and C17.
- These are observations on one batch of 20 questions, not error rates.

## Observed causes

Causes are read from the returned SQL and from the HTTP status. The cause of each cell is in the column `explanation`
of [`model-question-comparison-en.csv`](../td1/model-question-comparison-en.csv).

1. **All 24 failed cells are on questions with an age condition** (23 wrong values and 1 invalid SQL). The
   period and product-list questions are correct for every model: 50 cells out of 50.
2. **Wrong values: the completed-age convention is broken.** Here are the patterns seen, with one or more cells each.
   - *Window of the wrong width or position.*
     - 20b on C02 keeps customers born in the last year (age 0), so it returns 0.
     - 20b on C08 shifts the window by one year, so it counts customers aged 24.
     - 20b on C11 uses a five-year window (ages 20 to 24).
   - *Year difference with the birthday passed, which covers only half the window.*
     - dots on C08, C15 and C18 misses customers born late in the previous year who are still 25.
   - *No upper bound.*
     - north on C08 counts ages 25 to 68.
     - north on C17 and dots on C16 do the same kind of thing.
   - *The birth year itself compared to 25.*
     - north on C09 and C10: the condition is never true, so the result is 0.
   - *Wrong reference date.*
     - qwen on C09 uses the order date instead of 2026-09-26.
   - *Contradictory conditions.*
     - qwen on C15, dots on C10 and dots on C17 write conditions that can never all hold, so the result is 0.
   - *The boundary day.*
     - qwen on C17 drops C001 (born 2001-09-25, exactly 25) and adds C004 (born 2000-09-25, already 26).

   Every filter that is too narrow returns **0** through `COALESCE(SUM(...), 0)`. On C09, north, qwen and dots all
   return 0: we flagged this shared wrong value for TD 2.
3. **Invalid SQL, not a wrong value.** north on C02 writes the alias `AS age` inside the `WHERE` expression.
   - SQLite returns `syntax error near "AS"`, so the query does not run.
   - The status is `sql_invalid` and there is no value.
   - The logic also compares the birth year itself to 25.
4. **Access failure, not a wrong answer.** On the first attempt of C16 to C20, qwen received **HTTP 429**: `Rate limit
   reached … service tier on_demand on output tokens per minute (OTPM): Limit 1000`.
   - These calls return no SQL, no value and no token count. The fields stay empty, which is different from 0.
   - The single allowed retry, 4 to 12 seconds later, succeeded every time.
   - On the retry, C16, C18 and C20 are correct. C17 and C19 are wrong, because of the age logic, not the access.
   - The error message itself gives the cause. The questions were sent about 3 seconds apart, and the output tokens
     of the last minute added up. On C16, 846 tokens were already used and 233 were requested, which is more than the
     limit of 1,000. The same thing happened on C17 to C20 (876 + 132, 948 + 229, 913 + 211, 948 + 229).

## One trace explained

The two lines of cell `groq:qwen/qwen3.8-27b:C16` in `traces-td1.csv` share the fingerprint `ebc89bbc…`.

| Attempt | Time (UTC) | HTTP | Verdict | Value | Tokens in / out | `cost_native` | Latency |
|---:|---|---|---|---:|---|---|---:|
| 1 | 13:48:54 | 429 | `not_executed` | empty | empty / empty | empty | 68.6 ms |
| 2 | 13:49:00 | 200 | `correct` | 376,740 = reference | 620 / 175 | empty | 625.7 ms |

- The first attempt is a **failed access**: the call was refused before any answer. Its missing token counts stay
  empty; they are not zero.
- The final status is taken from the last attempt, and both attempts are kept.
- `cost_native` is empty on both lines because Groq returns no native cost. The OpenRouter `:free` lines carry
  `cost_native = 0`.

## Placement in the portfolio

From [`five-model-summary-en.csv`](../td1/five-model-summary-en.csv), with public indexes from the portfolio
snapshot of 2026-09-28.

| Model | Public index | Access used | Result |
|---|---:|---|---:|
| `qwen/qwen3.8-27b` | 33.7 | Groq Free plan | 15/20 |
| `openai/gpt-oss-120b` | 11.6 | Groq Free plan | 20/20 |
| `openai/gpt-oss-20b` | 9 | Groq Free plan | 17/20 |
| `cohere/north-mini-code:free` | N/A (not in the portfolio) | OpenRouter `:free`, max price 0 | 12/20 |
| `dots-studio/dots-3-note-preview:free` | N/A (not in the portfolio) | OpenRouter `:free`, max price 0 | 12/20 |

- **The public index does not predict success on our questions.** qwen has the highest index but is third on this
  batch. gpt-oss-120b has a lower index and is the only model correct on all 20 questions.
- Paid-route prices were recorded in the summary on 2026-10-21. In TD 3 they are replaced by the dated prices of the
  day ([`td3/day-prices.csv`](../td3/day-prices.csv)).
- For north and dots, no paid route of the exact same model is documented, so their price stays N/A.

## Limits

- Twenty questions and one run per cell at temperature 0. This is an observation of one batch: no general error rate,
  no permanent ranking, no guarantee.
- The five models were called from five members' accounts. The 429 errors come from the Groq account that ran qwen,
  so another account or another minute could give a different result.
- In the repository, the scripted independent check covers C01 to C03 (`check_ref.py`). C09 was re-checked in TD 2.
  The cross-checks between members and the instructor's check against the answer key happened in the room and are not
  recorded in a file.
- The families are small: F2b has one question and the combined family has five.
- The plenary and the marking of the session are not recorded here.

## Contributions

Contributions read from the commits of 21 October 2026.

| Member | Contribution |
|---|---|
| Titouan Ducourau | repository creation, reference C20 |
| Thanh Son Potherat | references C13 to C15; role A traces (gpt-oss-120b) |
| Deborah Mosseri | references C07 to C09 and C16 to C19, format fix of C20; role C traces (north); merged traces (105 attempts); comparison CSV, five-model summary and pivot |
| Raphael Kaufmann | references C10 to C12; role B traces (gpt-oss-20b) |
| Clément Phung | references C01 to C03, checked with `check_ref.py`; merge of C01 to C06; role D traces (qwen) |
| MaxouSpirou | references C03 to C06; role E traces (dots) |
| ElRadiat0r | upload of the kit files to the repository |
| Fabiola Meffo Faha | to be completed by the member |

## Next steps (TD 2)

- Implement `vote_k_sur_n` and run it on these traces.
- Examine C09, where three models return the same wrong value 0: it is a wrong-consensus candidate.
- Write a routing rule per family. F1 and F3 are correct for every model; the age families need the model that
  succeeds on them, plus a check.
