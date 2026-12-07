version: v2 — Few-shot examples (`5ed8693`, tag: `prompt-v2`)

- prompt changes: Added 4 general few-shot examples (date-filtered net spending, category join with `line_total`, positive refund with `ABS`, and an unanswerable question) while keeping all v1 instructions unchanged.
- Scratch observations: Groq (`qwen3.8-27b`) stayed at 8/8 (100%). OpenAI (`gpt-4o-mini`) improved from 4/8 to 6/8 (75%), fixing both `date_filter` (`S02`) and `hard_refund` (`S07`), though it still failed `S03` (double-counting `receipts.total_amount` on a `line_items` join) and `S06` (filtering `is_refund = 0` on net spending). Pre-eval decision: KEEP — clear gain on scratch without altering v1 rules; remaining errors show the limit of pure few-shot prompting and motivate v3.
- eval results:
- groq/qwen/qwen3.8-27b: Majority accuracy **47/50 (94.0%)** (-2.00 pp vs. v1) | Normal: 40/40, Hard: 7/10 | Avg 1st-pass: 94.0%, Avg final: 94.0% | Fallback fixed: 0 (0 val. errors) | Unstable: 0 | Tokens: 103,428 in / 13,445 out | Cost: $0.0000 | Weak topics: `hard_mixed_category` (1/2), `hard_time_period` (1/3); failed: `E41`, `E43`, `E48`.
  - openai/gpt-4o-mini-2024-07-18: Majority accuracy **42/50 (84.0%)** (+14.00 pp vs. v1) | Normal: 35/40, Hard: 7/10 | Avg 1st-pass: 84.0%, Avg final: 84.0% | Fallback fixed: 0 (0 val. errors) | Unstable: 0 | Tokens: 96,138 in / 10,163 out | Cost: $0.0205 | Weak topics: `date_filter` (9/10), `hard_mixed_category` (1/2), `hard_time_period` (1/3), `having_avg_extreme` (7/8), `multi_table_join` (9/12); failed: `E17`, `E21`, `E27`, `E32`, `E36`, `E41`, `E43`, `E48`.
- regressions:
- groq/qwen/qwen3.8-27b: 1 regression (`E48`), 0 fixed.
  - openai/gpt-4o-mini-2024-07-18: 2 regressions (`E27`, `E32`), 9 fixed (`E11`, `E13`, `E15`, `E18`, `E22`, `E23`, `E30`, `E46`, `E47`).
