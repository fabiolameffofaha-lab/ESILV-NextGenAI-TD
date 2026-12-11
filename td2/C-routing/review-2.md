# Review 2 - Step 3 (Pair C): points raised

Source: points raised in the internal cross-review of [`reports/td2.md`](../../reports/td2.md#internal-cross-review).

1. **Rule vs code.** For customer figures on F2b and Combined, the rule (section 2 of [`README.md`](README.md))
   requires "3-of-5 quorum + deterministic check", but `required_checks` in [`atelier-routage.py`](atelier-routage.py)
   returns only "3-of-5 quorum" (scenarios "combined customer figure" and "F2b customer, Groq 429"). The rule is
   the one to keep: on C10, C15 and C17 the 3-of-5 quorum abstains.
2. **Panel of the 2-of-3 dashboards on F2b and Combined.** With the fixed panel (120b, cohere, qwen), all four
   2-of-3 abstentions fall on these families (C10, C15, C17, C19). The panel should be named, or the fallback
   after an abstention stated (deterministic check).
3. **Quota.** The 50 free requests per day of cohere are not modelled in the simulator.

Status: not corrected in TD 2.
