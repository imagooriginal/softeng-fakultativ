version: v4 — Explicit net spending & refund rule (`<commit_hash>`, tag: `prompt-v4`)

- prompt changes: Added an explicit domain rule on top of v3 forbidding `is_refund` filtering on net spending queries (since refund rows already store negative amounts), and specifying that `is_refund` should only be filtered when explicitly asking for refunds only (`is_refund = 1`) or non-refund purchases only (`is_refund = 0`).
- Scratch observations: OpenAI (`gpt-4o-mini`) improved from 6/8 (75.0%) to 7/8 (87.5%, 6/6 normal), fixing `S06` as hypothesized; only `S07` remained failed (summing `receipts.total_amount` instead of `line_items.line_total` on a `line_items` join). OpenRouter (`qwen3.8-27b`) maintained 8/8 (100%, 1 validation error fixed by fallback). Pre-eval decision: KEEP — clean, targeted improvement ready for full eval.
- eval results: _(...)_
- regressions: _(...)_
