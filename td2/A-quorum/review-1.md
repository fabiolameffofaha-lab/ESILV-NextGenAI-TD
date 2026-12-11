# Review 1 - Step 1 (Pair A): re-run of the vote

Source: internal cross-review of [`reports/td2.md`](../../reports/td2.md#internal-cross-review). Each step was
re-run by another pair on a second member's machine (Windows 11, Python 3.14), with no network call.

| Re-run | Result |
|---|---|
| `td1/atelier-vote.py`, [`td2-compare-vote.py`](td2-compare-vote.py) | same 4 synthetic decisions; [`td2-vote-decisions.jsonl`](td2-vote-decisions.jsonl) regenerated identical |
| edge cases of `vote_k_sur_n` (value 0, all errors, error carrying a value, 2-2 tie, k = n, invalid k, duplicate) | contract respected in every case |
| hand count of the 40 decisions by Pair B ([`../B-consensus/README.md`](../B-consensus/README.md), section 6) | 20/20 questions match |

## Re-run after the repository restructure (11 December 2026)

The script moved from `kit-td1/` to `td2/A-quorum/` and now reads the kit from `td1/`. Re-run from the root:

```
python td2/A-quorum/td2-compare-vote.py --json td2-vote-decisions.jsonl
```

The table printed and the JSONL file are byte-identical to those produced before the move.
