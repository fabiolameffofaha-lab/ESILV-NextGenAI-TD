# Review 1 - Step 2 (Pair B): re-run of the wrong consensus

Source: internal cross-review of [`reports/td2.md`](../../reports/td2.md#internal-cross-review). Each step was
re-run by another pair on a second member's machine (Windows 11, Python 3.14), with no network call.

| Re-run | Result |
|---|---|
| [`pair_b_wrong_consensus.py`](pair_b_wrong_consensus.py) | same output as the evidence file [`td2-pair-b-output.txt`](td2-pair-b-output.txt) |

## Re-run after the repository restructure (11 December 2026)

The script moved from `kit-td1/` to `td2/B-consensus/` and now reads the traces, the reference and the
database from `td1/`. Re-run from the root:

```
python td2/B-consensus/pair_b_wrong_consensus.py
```

The output is byte-identical to the output produced before the move.
