# TD 2 - The quorum, then the routing rule (18 November 2026)

TD 2 makes no provider call: every step works on the stored TD 1 traces
([`../td1/traces-td1.csv`](../td1/traces-td1.csv), 105 attempts, nature `real`) and on
[`../td1/reference-td1.csv`](../td1/reference-td1.csv). The session report is
[`../reports/td2.md`](../reports/td2.md).

| Folder | Pair | Step | Content |
|---|---|---|---|
| [`A-quorum/`](A-quorum/README.md) | A: Maxence Collin, Clément Phung | 1 | `vote_k_sur_n` (in [`../td1/skeleton-multi-llm-en.py`](../td1/skeleton-multi-llm-en.py)), fixed 2-of-3 panel vs 3-of-5 quorum, the 20 decisions |
| [`B-consensus/`](B-consensus/README.md) | B: Titouan Ducourau, Raphael Kaufmann, Deborah Mosseri | 2 | Wrong consensus on C09, SQL root cause, delta query, independent check, hand count of the votes |
| [`C-routing/`](C-routing/README.md) | C: Fabiola Meffo Faha, Thanh Son Potherat | 3 | Rates per family, one-page routing rule, simulator before and after adaptation |
| [`step4-plenary.md`](step4-plenary.md) | all | 4 | What the three steps show together |

Each pair folder holds its `README.md`, its code, its outputs, `review-1.md` (re-run by another pair) and
`review-2.md` (points raised or checks made).

## Commands

From the root of the repository, Python 3.10 or later, standard library only, no key, no network call:

```
python td2/A-quorum/td2-compare-vote.py --json td2/A-quorum/td2-vote-decisions.jsonl
python td2/B-consensus/pair_b_wrong_consensus.py
cd td2/C-routing && python atelier-routage-original.py && python atelier-routage.py
```

On Windows, if the console cannot print a character, set `PYTHONIOENCODING=utf-8` first.
