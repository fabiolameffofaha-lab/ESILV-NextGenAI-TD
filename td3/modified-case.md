# TD 3 - Step 5: the modified case

**The fact** ([`modified-case-en.md`](modified-case-en.md)): this morning the provider withdrew `openai/gpt-oss-120b`. Every call to it is refused before any answer: HTTP 404, no value, no token.

Everything below is written by one command, from the root of the repository, with no network call:

```
python td3/build_modified_case.py
```

It applies the fact to the traces of step 1 with the counting code of step 1 and writes [`modified-case-table.csv`](modified-case-table.csv) (same columns as the first table). The first table, [`configuration-table.csv`](configuration-table.csv), is not rewritten.

## 1. The new table

Amounts in USD excluding tax. Real spend is 0 on every line (free plans; a refused call is not billed).

| Configuration | Right / wrong / no answer | Attempts (refused) | Coverage | API equivalent | Per question | Known subtotal |
|---|---|---:|---:|---:|---:|---:|
| 1. gpt-oss-20b alone | 17 / 3 / 0 | 20 (0) | 20/20 | 0.00400250 | 0.00020013 | 0.00400250 |
| 2. gpt-oss-120b alone | 0 / 0 / 20 | 20 (20) | 0/0 | 0.00000000 | 0.00000000 | 0.00000000 |
| 3. model of the day alone (ling-3.0-flash-sante:free) | 18 / 2 / 0 | 20 (0) | 0/20 | N/A | N/A | N/A |
| 4. 2-of-3 quorum of TD 2 | 12 / 1 / 7 | 65 (25) | 20/40 | N/A | N/A | 0.02112240 |
| 5. 2-of-3 quorum of the day | 15 / 0 / 5 | 60 (20) | 20/40 | N/A | N/A | 0.00400250 |
| 6a. TD 2 routing rule, use: internal dashboard | 11 / 0 / 9 | 36 (14) | 6/22 | N/A | N/A | 0.00821840 |
| 6b. TD 2 routing rule, use: figure shown to a customer | 11 / 0 / 9 | 69 (25) | 22/44 | N/A | N/A | 0.01844302 |
| 7. 3-of-5 quorum of the five TD 1 models (optional) | 12 / 1 / 7 | 105 (25) | 40/80 | N/A | N/A | 0.02512490 |
| 8. gpt-oss-20b alone + deterministic check (next model, modified case only) | 17 / 0 / 3 | 20 (0) | 20/20 | 0.00400250 | 0.00020013 | 0.00400250 |

- The refused calls are in `attempts` and in `access_failures`, not in `known_usage_attempts`.
- A line with a model that has no dated price keeps N/A, its coverage and its known subtotal.
- Line 2: every call is refused, so there is nothing to price: the cost of the calls is 0, with no answer.
- Line 8 is added for this case only: the next model of our recommendation (`gpt-oss-20b`), with the same deterministic check. It is not in the first table.

## 2. The new decision

Same use case (figure shown to a customer), same costs as [`decision.md`](decision.md): **50 USD per error, 5 USD per abstention**.

```
total per question = calls per question + (wrong / 20) x 50 + (no answer / 20) x 5
```

| Line of the new table | Right / wrong / no answer | Calls per question | Errors part | Abstentions part | **Total per question** |
|---|---|---:|---:|---:|---:|
| 1. gpt-oss-20b alone | 17 / 3 / 0 | 0.00020013 | 7.50 | 0.00 | **7.50020013** |
| 2. gpt-oss-120b alone | 0 / 0 / 20 | 0.00000000 | 0.00 | 5.00 | **5.00000000** |
| 3. model of the day alone (ling-3.0-flash-sante:free) | 18 / 2 / 0 | N/A | 5.00 | 0.00 | **N/A** (errors + abstentions = 5.00) |
| 4. 2-of-3 quorum of TD 2 | 12 / 1 / 7 | N/A | 2.50 | 1.75 | **N/A** (errors + abstentions = 4.25) |
| 5. 2-of-3 quorum of the day | 15 / 0 / 5 | N/A | 0.00 | 1.25 | **N/A** (errors + abstentions = 1.25) |
| 6b. TD 2 routing rule, use: figure shown to a customer | 11 / 0 / 9 | N/A | 0.00 | 2.25 | **N/A** (errors + abstentions = 2.25) |
| 7. 3-of-5 quorum of the five TD 1 models (optional) | 12 / 1 / 7 | N/A | 2.50 | 1.75 | **N/A** (errors + abstentions = 4.25) |
| 8. gpt-oss-20b alone + deterministic check (next model, modified case only) | 17 / 0 / 3 | 0.00020013 | 0.00 | 0.75 | **0.75020013** |

**Recommended: line 8, `openai/gpt-oss-20b` alone with the deterministic check** (guard on 0 and recomputation of the age window, `decision.md` section 4).

- Total per question: 0.00020013 + 3/20 x 5 = **0.75020013 USD**.
- On this batch the check rejects the 3 wrong values of 20b (C02, C08, C11, all age questions): 17 of 20 right, 0 of 20 wrong, 3 of 20 go to an analyst.
- Line 1 (20b with no check) shows its 3 wrong figures: 7.50020013 USD per question. A customer figure keeps a check.
- Line 2 (our first recommendation) gives no answer any more: 5.00000000 USD per question, every question goes to an analyst.
- Line 5 (quorum of the day) has no error but 5 abstentions (1.25 USD) and a total of N/A; it also needs the day model, which has no endpoint and only replayed traces.

These frequencies are observations of one batch of 20 questions, not error rates.

## 3. The difference explained

| Line | Right / wrong / no answer | Attempts (refused) | Coverage | Cost per question | What changes and why |
|---|---|---|---|---|---|
| 1 | 17 / 3 / 0 | 20 (0) | 20/20 | 0.00020013 | Does not change: this line never calls the withdrawn model. |
| 2 | 20 / 0 / 0 &rarr; 0 / 0 / 20 | 20 (0) &rarr; 20 (20) | 20/20 &rarr; 0/0 | 0.00037835 &rarr; 0.00000000 | The 20 calls are refused (HTTP 404): 20 access failures, no token, cost 0, no answer on any question. 20 right answers become 20 questions with no answer. |
| 3 | 18 / 2 / 0 | 20 (0) | 0/20 | N/A | Does not change: this line never calls the withdrawn model. |
| 4 | 15 / 1 / 4 &rarr; 12 / 1 / 7 | 65 (5) &rarr; 65 (25) | 40/60 &rarr; 20/40 | N/A | 120b keeps its seat (n = 3, k = 2) and does not vote: an answer needs north and qwen to agree. Its 20 calls are refused, so coverage loses the 20 priced calls of 120b. |
| 5 | 20 / 0 / 0 &rarr; 15 / 0 / 5 | 60 (0) &rarr; 60 (20) | 40/60 &rarr; 20/40 | N/A | 120b keeps its seat and does not vote: an answer needs 20b and the day model to agree. They disagree on the five questions where one of them is wrong (C02, C08, C11, C18, C19): five questions with no answer, and no wrong answer. |
| 6a | 16 / 0 / 4 &rarr; 11 / 0 / 9 | 36 (4) &rarr; 36 (14) | 16/32 &rarr; 6/22 | N/A | Rule text unchanged. F2 goes to 120b: refused; the rule says wait for the reset, then the paid route of the same model, then abstain. No route serves the model, so the four F2 questions have no answer. The 2-of-3 quorums of F2b and combined lose the vote of 120b. |
| 6b | 17 / 0 / 3 &rarr; 11 / 0 / 9 | 69 (5) &rarr; 69 (25) | 42/64 &rarr; 22/44 | N/A | Rule text unchanged. F2: 120b refused, no other route, abstention (same as 6a). The 2-of-3 and 3-of-5 quorums keep n and k with 120b not voting; the deterministic check stays. |
| 7 | 14 / 1 / 5 &rarr; 12 / 1 / 7 | 105 (5) &rarr; 105 (25) | 60/100 &rarr; 40/80 | N/A | 120b keeps its seat (n = 5, k = 3) and does not vote: three of the four other models must agree. |

**The recommendation changes**: from line 2 (120b alone + check, 0.00037835 USD per question) to line 8 (20b alone + check, 0.75020013 USD per question).

**Cost of the withdrawal for our use case**: 0.75020013 - 0.00037835 = **0.74982178 USD per question**. Almost all of it is the 3 questions of 20 that now go to an analyst; the calls themselves get cheaper.

## Check before the commit

- [x] On each line of the new table, right + wrong + no answer = 20, and the cost per question is divided by 20 (asserted by the script).
- [x] The refused calls are in `attempts` and in `access_failures`, and not in `known_usage_attempts`.
- [x] A line with a model that has no dated price keeps N/A, its coverage and its known subtotal.
- [x] The customer use case keeps a deterministic check, for the next model too (line 8).
- [x] Each figure of the new decision is read in the new table.
