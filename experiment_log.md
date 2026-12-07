version: v0 — Baseline prompt (`4d5dc0f`, tag: `eval-frozen`)

- prompt changes: Minimal baseline prompt containing only the SQLite schema and required JSON output schema (`answerable`, `sql`, `reasoning`), without explicit role framing, domain context (`is_refund` sign convention, reference date), or few-shot examples.
- Scratch observations: Baseline sanity check on the 8-question scratch set; frequent schema hallucinations, wrong date comparisons, and missing `ABS()` / refund sign handling. Pre-eval decision: KEEP — frozen as baseline reference (`eval-frozen`).
- eval results:
  - `groq/qwen/qwen3.8-27b`: Majority accuracy 30/50 (60.0%) | Cost: $0.0000
  - `openai/gpt-4o-mini-2024-07-18`: Majority accuracy 27/50 (54.0%)
- regressions: None (initial baseline).

---

## version: v1 — Clearer instructions & database context (`714992f`, tag: `prompt-v1`)

- prompt changes: Added structured role framing (`SQLite expert`), explicit database context (`is_refund = 1` carries negative amounts, reference date `2025-12-31`, past dates allowed), read-only standard SQLite syntax rules, and strict schema adherence instructions.
- Scratch observations: Strong accuracy jump across both models on `scratch` (`qwen3.8-27b` reached 8/8, `gpt-4o-mini` improved to 4/8), confirming that explicit domain and SQLite constraints resolve most baseline errors. Pre-eval decision: KEEP — promoted to full `eval`.
- eval results:
  - `groq/qwen/qwen3.8-27b`: Majority accuracy 48/50 (96.0%) (+36.00 pp vs. v0) | Cost: $0.0000
  - `openai/gpt-4o-mini-2024-07-18`: Majority accuracy 5/50 (70.0%) (+16.00 pp vs. v0)
- regressions: See `python -u src/analyze.py --compare v0 v1` for exact per-item diffs.

---

version: v2 — Few-shot examples (`5ed8693`, tag: `prompt-v2`)

- prompt changes: Added 4 general few-shot examples (date-filtered net spending, category join with `line_total`, positive refund with `ABS`, and an unanswerable question) while keeping all v1 instructions unchanged.
- Scratch observations: Groq (`qwen3.8-27b`) stayed at 8/8 (100%). OpenAI (`gpt-4o-mini`) improved from 4/8 to 6/8 (75%), fixing both `date_filter` (`S02`) and `hard_refund` (`S07`), though it still failed `S03` (double-counting `receipts.total_amount` on a `line_items` join) and `S06` (filtering `is_refund = 0` on net spending). Pre-eval decision: KEEP — clear gain on scratch without altering v1 rules; remaining errors show the limit of pure few-shot prompting and motivate v3.
- eval results:
  - groq/qwen/qwen3.8-27b: Majority accuracy **47/50 (94.0%)** (-2.00 pp vs. v1) | Normal: 40/40, Hard: 7/10 | Avg 1st-pass: 94.0%, Avg final: 94.0% | Fallback fixed: 0 (0 val. errors) | Unstable: 0 | Tokens: 103,428 in / 13,445 out | Cost: $0.0000 | Weak topics: `hard_mixed_category` (1/2), `hard_time_period` (1/3); failed: `E41`, `E43`, `E48`.
  - openai/gpt-4o-mini-2024-07-18: Majority accuracy **42/50 (84.0%)** (+14.00 pp vs. v1) | Normal: 35/40, Hard: 7/10 | Avg 1st-pass: 84.0%, Avg final: 84.0% | Fallback fixed: 0 (0 val. errors) | Unstable: 0 | Tokens: 96,138 in / 10,163 out | Cost: $0.0205 | Weak topics: `date_filter` (9/10), `hard_mixed_category` (1/2), `hard_time_period` (1/3), `having_avg_extreme` (7/8), `multi_table_join` (9/12); failed: `E17`, `E21`, `E27`, `E32`, `E36`, `E41`, `E43`, `E48`.
- regressions:
  - groq/qwen/qwen3.8-27b: 1 regression (`E48`), 0 fixed.
  - openai/gpt-4o-mini-2024-07-18: 2 regressions (`E27`, `E32`), 9 fixed (`E11`, `E13`, `E15`, `E18`, `E22`, `E23`, `E30`, `E46`, `E47`).

---

version: v3 — Stricter format and SQL rules (`77e506b`, tag: `prompt-v3`)

- prompt changes: Added stricter SQL and formatting rules: mandatory `COALESCE(..., 0)` and `ROUND(..., 2)` on numeric aggregations, strictly standard SQLite syntax (explicitly disallowing non-SQLite functions), and a strict rule to reject queries referencing missing schema columns. Updated the few-shot examples to match the new `ROUND(COALESCE(...))` format. _(Infrastructure note: due to Groq free-tier daily token limits and temporarily unavailable Developer tier upgrades, `qwen/qwen3.8-27b` is evaluated via OpenRouter from v3 onward.)_
- Scratch observations: OpenRouter (`qwen3.8-27b`) achieved 8/8 (100%) with 0 validation errors. OpenAI (`gpt-4o-mini`) remained at 6/8 (75%): `S03` was fixed, `S07` regressed (summed `receipts.total_amount` instead of `line_items.line_total`), and `S06` still filtered `is_refund = 0` on net spending. Both models strictly followed the new `ROUND(COALESCE(..., 0), 2)` rule. Pre-eval decision: KEEP — ready for full eval to measure the impact of stricter SQL/formatting rules.
- eval results:
  - `openai/gpt-4o-mini-2024-07-18`: Majority accuracy 42/50 (84.0%) (+0.00 pp vs. v2) | Normal: 36/40, Hard: 6/10 | Avg 1st-pass: 83.3%, Avg final: 83.3% | Fallback fixed: 0 (0 val. errors) | Unstable: 1 (`E42`: 2/3) | Tokens: 123,738 in / 10,684 out | Cost: $0.0250 | Weak topics: `hard_mixed_category` (1/2), `hard_refund` (2/3), `hard_time_period` (1/3), `having_avg_extreme` (7/8), `multi_table_join` (9/12); `date_filter` reached 10/10; failed: `E27`, `E28`, `E32`, `E36`, `E41`, `E43`, `E46`, `E48`.
  - `openrouter/qwen/qwen3.8-27b`: Majority accuracy 43/50 (86.0%) (-8.00 pp vs. v2 on Groq) | Normal: 37/40, Hard: 6/10 | Avg 1st-pass: 78.0%, Avg final: 84.7% | Fallback fixed: 10 (27 1st-pass val. errors) | Unstable: 6 (`E16`, `E30`, `E35`, `E36`, `E37`, `E42`) | Tokens: 164,832 in / 58,852 out | Cost: $0.0940 | Weak topics: `date_filter` (9/10), `hard_refund` (2/3), `hard_time_period` (0/3), `multi_table_join` (10/12); failed: `E16`, `E25`, `E32`, `E41`, `E42`, `E43`, `E46`.
- regressions:
  - `openai/gpt-4o-mini-2024-07-18`: 2 regressions (`E28`, `E46`), 2 fixed (`E17`, `E21`).
  - `openrouter/qwen/qwen3.8-27b`: 5 regressions (`E16`, `E25`, `E32`, `E42`, `E46`), 1 fixed (`E48`).

---

version: v4 — Explicit net spending & refund rule (`450a95f`, tag: `prompt-v4`)

- prompt changes: Added an explicit domain rule on top of v3 forbidding `is_refund` filtering on net spending queries (since refund rows already store negative amounts), and specifying that `is_refund` should only be filtered when explicitly asking for refunds only (`is_refund = 1`) or non-refund purchases only (`is_refund = 0`).
- Scratch observations: OpenAI (`gpt-4o-mini`) improved from 6/8 (75.0%) to 7/8 (87.5%, 6/6 normal), fixing `S06` as hypothesized; only `S07` remained failed (summing `receipts.total_amount` instead of `line_items.line_total` on a `line_items` join). OpenRouter (`qwen3.8-27b`) maintained 8/8 (100%, 1 validation error fixed by fallback). Pre-eval decision: KEEP — clean, targeted improvement ready for full eval.
- eval results:
  - openai/gpt-4o-mini-2024-07-18: Majority accuracy 42/50 (84.0%) (+0.00 pp vs. v3) | Normal: 36/40, Hard: 6/10 | Avg 1st-pass: 83.3%, Avg final: 83.3% | Fallback fixed: 0 (0 val. errors) | Unstable: 1 (`E47`: 2/3) | Tokens: 138,888 in / 10,727 out | Cost: $0.0273 | Weak topics: `hard_mixed_category` (1/2), `hard_refund` (2/3), `hard_time_period` (1/3), `having_avg_extreme` (7/8), `multi_table_join` (9/12); failed: `E27`, `E28`, `E32`, `E39`, `E41`, `E43`, `E46`, `E48`.
  - openrouter/qwen/qwen3.8-27b: Majority accuracy 43/50 (86.0%) (+0.00 pp vs. v3) | Normal: 36/40, Hard: 7/10 | Avg 1st-pass: 78.0%, Avg final: 83.3% | Fallback fixed: 8 (26 1st-pass val. errors) | Unstable: 8 (`E14`, `E17`, `E19`, `E20`, `E25`, `E35`, `E36`, `E46`) | Tokens: 181,894 in / 56,701 out | Cost: $0.0914 | Weak topics: `date_filter` (9/10), `hard_refund` (2/3), `hard_time_period` (1/3), `having_avg_extreme` (6/8), `multi_table_join` (11/12); failed: `E16`, `E32`, `E36`, `E37`, `E41`, `E43`, `E46`.
- regressions:
  - openai/gpt-4o-mini-2024-07-18: 1 regression (`E39`), 1 fixed (`E36`).
  - openrouter/qwen/qwen3.8-27b: 2 regressions (`E36`, `E37`), 2 fixed (`E25`, `E42`).

  ## version: v5a (candidate) — Aggressive compression, 2 few-shots REJECTED

- prompt changes: Compressed wording across all sections and removed the first 2 positive few-shot examples to maximize token savings.
- Scratch observations:
  - `openai/gpt-4o-mini-2024-07-18`: dropped from 7/8 (87.5%) to **5/8 (62.5%)** (Normal: 4/6, Hard: 1/2). Input tokens dropped by 35% (7,407 → 4,807), but removing both positive spending examples caused over-rejection (`S03`, `S07` falsely marked `answerable=false`) and double-counting (`S06` summed `receipts.total_amount` instead of `line_items.line_total`).
  - `openrouter/qwen/qwen3.8-27b`: dropped from 8/8 (100%) to **7/8 (87.5%)** (`S06` failed after fallback); despite 25% fewer input tokens, fallback retries increased output tokens and total cost ($0.0044 → $0.0054).
- Decision: REJECT — not promoted to `eval` and not tagged. Restoring the `Groceries` `line_total` example to fix over-rejection and join granularity.

## version: v5 — Token-efficient compressed prompt, 3 few-shots (`117418f`, tag: `prompt-v5`) KEPT

- prompt changes: Kept the compressed `v5a` wording, but restored the single `Groceries` `line_total` few-shot example (3 examples total instead of 4; removed only the March 2024 date-range example).
- Scratch observations: Performance bounced back to expected levels on `scratch` while retaining token savings.
- Decision:KEEP — frozen as `prompt-v5` and promoted to full `eval`.
- eval results:
  - openai/gpt-4o-mini-2024-07-18: Majority accuracy 35/50 (70.0%) (-14.00 pp vs. v4; +16.00 pp vs. v0) | Normal: 30/40, Hard: 5/10 | Avg 1st-pass: 70.7%, Avg final: 70.7% | Fallback fixed: 0 (0 val. errors) | Unstable: 5 (`E13`, `E16`, `E32`, `E37`, `E42`) | Tokens: 102,888 in / 9,700 out | Cost: $0.0213 | Weak topics: `date_filter` (5/10, down from 10/10), `hard_mixed_category` (0/2), `hard_refund` (2/3), `hard_time_period` (1/3), `having_avg_extreme` (5/8), `multi_table_join` (10/12); failed: `E12`, `E15`, `E16`, `E17`, `E19`, `E27`, `E32`, `E35`, `E36`, `E37`, `E41`, `E43`, `E46`, `E47`, `E48`.
  - openrouter/qwen/qwen3.8-27b: Majority accuracy 40/50 (80.0%) (-6.00 pp vs. v4; +20.00 pp vs. v0) | Normal: 34/40, Hard: 6/10 | Avg 1st-pass: 70.0%, Avg final: 76.0% | Fallback fixed: 9 (43 1st-pass val. errors) | Unstable: 14 | Tokens: 151,215 in / 66,398 out | Cost: $0.1049 | Weak topics: `date_filter` (6/10), `hard_refund` (2/3), `hard_time_period` (0/3), `having_avg_extreme` (7/8), `simple_filter_agg` (9/10); `multi_table_join` hit 12/12; failed: `E09`, `E11`, `E16`, `E19`, `E20`, `E36`, `E41`, `E42`, `E43`, `E46`.
- regressions:
  - openai/gpt-4o-mini-2024-07-18: 9 regressions vs. v4 (`E12`, `E15`, `E16`, `E17`, `E19`, `E35`, `E36`, `E37`, `E47`), 2 fixed (`E28`, `E39`). Removing the March 2024 date-range example directly caused a 50% drop in `date_filter` accuracy.
  - openrouter/qwen/qwen3.8-27b: 5 regressions vs. v4 (`E09`, `E11`, `E19`, `E20`, `E42`), 2 fixed (`E32`, `E37`). Compression also triggered 43 validation errors and fallback retries, increasing output tokens and making v5 more expensive than v4 ($0.1049 vs. $0.0914).
