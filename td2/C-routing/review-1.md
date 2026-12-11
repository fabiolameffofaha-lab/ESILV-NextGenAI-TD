# Review 1 - Step 3 (Pair C): re-run of the routing simulator

Source: internal cross-review of [`reports/td2.md`](../../reports/td2.md#internal-cross-review). Each step was
re-run by another pair on a second member's machine (Windows 11, Python 3.14), with no network call.

| Re-run | Result |
|---|---|
| [`atelier-routage-original.py`](atelier-routage-original.py), [`atelier-routage.py`](atelier-routage.py) | identical to [`routage-before.jsonl`](routage-before.jsonl) / [`routage-after.jsonl`](routage-after.jsonl); the 25 rates per family recomputed from the traces match table 1 of [`README.md`](README.md) |

## Re-run after the repository restructure (11 December 2026)

Both simulators moved from `kit-td1/` to `td2/C-routing/`; they read no file. Re-run from this folder:

```
python atelier-routage-original.py
python atelier-routage.py
```

Both outputs are byte-identical to those produced before the move.
