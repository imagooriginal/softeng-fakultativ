version: v3 — Stricter format and SQL rules (`<commit_hash>`, tag: `prompt-v3`)

- prompt changes: Added stricter SQL and formatting rules: mandatory `COALESCE(..., 0)` and `ROUND(..., 2)` on numeric aggregations, strictly standard SQLite syntax (explicitly disallowing non-SQLite functions), and a strict rule to reject queries referencing missing schema columns. Updated the few-shot examples to match the new `ROUND(COALESCE(...))` format. _(Infrastructure note: due to Groq free-tier daily token limits and temporarily unavailable Developer tier upgrades, `qwen/qwen3.8-27b` is evaluated via OpenRouter from v3 onward.)_
- Scratch observations: OpenRouter (`qwen3.8-27b`) achieved 8/8 (100%) with 0 validation errors. OpenAI (`gpt-4o-mini`) remained at 6/8 (75%): `S03` was fixed, `S07` regressed (summed `receipts.total_amount` instead of `line_items.line_total`), and `S06` still filtered `is_refund = 0` on net spending. Both models strictly followed the new `ROUND(COALESCE(..., 0), 2)` rule. Pre-eval decision: KEEP — ready for full eval to measure the impact of stricter SQL/formatting rules.
- eval results: _(...)_
- regressions: _(...)_
