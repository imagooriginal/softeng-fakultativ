# Engineering an LLM Feature Like Software — Text-to-SQL (Receipts)

**Course:** Szoftvertechnológia (BMEVIMIAB04, 2026/27/1)  
**Assignment:** 23g — Engineering an LLM feature like software (Text-to-SQL, receipts)  
**Author:** Gonda Zoltán Sebestyén

This repository investigates whether treating LLM prompts like software—versioning them in Git, testing against a frozen evaluation set, and validating structured outputs—catches regressions that informal prompt editing misses.

---

## Summary of Results (`v0`–`v5`)

We evaluated **OpenAI `gpt-4o-mini-2024-07-18`** and **Qwen `qwen/qwen3.8-27b`** across six prompt versions (`v0`–`v5`) on the held-out 50-question `eval` set (`temperature = 0.0`, 3 runs per condition, scored by majority vote `>= 2/3`).

| Version  | Git Tag       | Prompt Iteration                                  | `gpt-4o-mini` (OpenAI) |       `qwen/qwen3.8-27b`        | Eval Cost (`GPT` / `Qwen`) | Key Takeaway                                                |
| :------- | :------------ | :------------------------------------------------ | :--------------------: | :-----------------------------: | :------------------------: | :---------------------------------------------------------- |
| **`v0`** | `eval-frozen` | Minimal baseline (schema + JSON format)           |   **54.0%** (27/50)    |     **60.0%** (30/50, Groq)     |       — / $0.0000\*        | Frequent schema hallucinations & date errors                |
| **`v1`** | `prompt-v1`   | Structured role, DB context & SQLite rules        |  **70.0%** (+16.0 pp)  |   **96.0%** (+36.0 pp, Groq)    |       — / $0.0000\*        | Largest single jump from clear rules & context              |
| **`v2`** | `prompt-v2`   | + 4 targeted few-shot examples                    |  **84.0%** (+14.0 pp)  |    **94.0%** (-2.0 pp, Groq)    |    $0.0205 / $0.0000\*     | **Optimal trade-off:** 0 val. errors, 0 unstable items      |
| **`v3`** | `prompt-v3`   | Stricter `COALESCE`/`ROUND` & SQLite rules        |  **84.0%** (+0.0 pp)   | **86.0%** (-8.0 pp, OpenRouter) |     $0.0250 / $0.0940      | Diminishing returns + provider-switch confounding           |
| **`v4`** | `prompt-v4`   | Explicit net spending (`is_refund`) rule          |  **84.0%** (+0.0 pp)   | **86.0%** (+0.0 pp, OpenRouter) |     $0.0273 / $0.0914      | Fixed `scratch` (`87.5%`), `+1 / -1` whack-a-mole on `eval` |
| **`v5`** | `prompt-v5`   | Compressed prompt + 3 few-shots (no date example) |  **70.0%** (-14.0 pp)  | **80.0%** (-6.0 pp, OpenRouter) |     $0.0213 / $0.1049      | Removing date example cut `date_filter` accuracy in half    |

_\*`v0`–`v2` Qwen evaluations ran on Groq free-tier (`$0.00`); from `v3` onward, Qwen was evaluated via OpenRouter due to Groq free-tier daily token limits._

### Core Findings

1. **Structure & Few-Shot Examples Drive Maximum Gains (`v0` → `v2`):** Clear SQLite constraints, domain context (`is_refund` negative sign convention), and 4 targeted few-shot examples boosted `gpt-4o-mini` by **+30.0 pp** (54% → 84%) and `qwen3.8-27b` by **+36.0 pp** (60% → 96%), eliminating all first-pass validation errors and run-to-run instability.
2. **Scratch Gate Caught a Bad Candidate Before Eval (`v5a` → `v5`):** An initial aggressive compression candidate (`v5a`, keeping only 2 few-shot examples) dropped `gpt-4o-mini` from 7/8 to 5/8 on `scratch` due to over-rejection (`answerable=false`) and double-counting (`SUM(receipts.total_amount)` on joins). It was rejected before `eval` and revised into `v5` by restoring the `Groceries` `line_total` example.
3. **Diminishing Returns & "Whack-a-Mole" Plateau (`v2` → `v4`):** Adding granular edge-case rules beyond `v2` yielded **+0.00 pp** net accuracy on `eval` while increasing input token consumption by ~44%, fixing individual cases at the cost of new regressions.
4. **Prompt Compression Backfires on Edge Patterns (`v4` → `v5`):** Removing the March 2024 date-range few-shot example to save tokens caused a **50% accuracy drop** on `date_filter` queries (`gpt-4o-mini`: 10/10 → 5/10). On Qwen, higher first-pass validation error rates (43 errors) triggered fallback retries that made the compressed `v5` **more expensive** ($0.1049) than `v4` ($0.0914).
5. **Validation + 1-Pass Error Feedback Recovery:** AST-based SQL validation (`sqlglot`) combined with a single error-feedback retry recovered **+6.0 to +6.7 pp** average accuracy per run on OpenRouter when malformed JSON or invalid SQL occurred.

---

## File Manifest (What Each File Is)

| File                                                                                         | What It Is                                                                                            | Tool & Model                                                                                     | Date                    | Part of the Work                                                           |
| :------------------------------------------------------------------------------------------- | :---------------------------------------------------------------------------------------------------- | :----------------------------------------------------------------------------------------------- | :---------------------- | :------------------------------------------------------------------------- |
| [`data/generate_db.py`](data/generate_db.py)                                                 | Deterministic synthetic receipt DB generator (`seed=42`)                                              | Python 3.11.9 (`sqlite3`)                                                                        | 2026-12-03              | Synthetic data generation                                                  |
| [`data/receipts.db`](data/receipts.db)                                                       | Generated SQLite receipt database (frozen)                                                            | SQLite (via `generate_db.py`)                                                                    | 2026-12-03              | Frozen read-only database                                                  |
| [`data/questions.json`](data/questions.json)                                                 | 50 `eval` + 8 `scratch` English questions                                                             | Manually authored (frozen at `eval-frozen`)                                                      | 2026-12-03              | Evaluation & scratch sets                                                  |
| [`data/reference_sql.json`](data/reference_sql.json)                                         | Ground-truth SQL queries, `answerable`, `order_sensitive` flags                                       | Manually authored & verified                                                                     | 2026-12-03              | Ground-truth SQL labels                                                    |
| [`prompts/text_to_sql.txt`](prompts/text_to_sql.txt)                                         | Versioned Text-to-SQL system prompt (`eval-frozen`, `prompt-v1`..`prompt-v5`)                         | Git-versioned prompt                                                                             | 2026-12-03 – 2026-12-07 | Prompt engineering (`v0`–`v5`)                                             |
| [`src/app.py`](src/app.py)                                                                   | Core feature: API client, Pydantic + `sqlglot` validation, RO SQLite execution, 1-turn fallback       | Python 3.11.9 (`openai==3.28.0`, `pydantic==2.14.0`, `sqlglot==30.37.0`, `python-dotenv==1.2.4`) | 2026-12-03 – 2026-12-07 | Core Text-to-SQL feature & guardrails                                      |
| [`src/verify_refs.py`](src/verify_refs.py)                                                   | Reference SQL verification script against `receipts.db`                                               | Python 3.11.9 (`sqlite3`)                                                                        | 2026-12-03              | Ground-truth label verification                                            |
| [`src/evaluate.py`](src/evaluate.py)                                                         | Evaluation harness (multi-run majority voting, token/cost logging, JSONL/JSON output)                 | Python 3.11.9 (`src/app.py`)                                                                     | 2026-12-07              | Multi-run evaluation & logging                                             |
| [`src/analyze.py`](src/analyze.py)                                                           | Per-version accuracy breakdown and version-to-version regression diffing                              | Python 3.11.9                                                                                    | 2026-12-07              | Accuracy & regression analysis                                             |
| `runs/v0_*`                                                                                  | Raw `.jsonl` and `_summary.json` logs for `v0` (`scratch` & `eval`)                                   | `openai/gpt-4o-mini-2024-07-18`, `groq/qwen/qwen3.8-27b`                                         | 2026-12-07              | `v0` baseline evaluation                                                   |
| `runs/v1_*`                                                                                  | Raw `.jsonl` and `_summary.json` logs for `v1` (`scratch` & `eval`)                                   | `openai/gpt-4o-mini-2024-07-18`, `groq/qwen/qwen3.8-27b`                                         | 2026-12-07              | `v1` evaluation                                                            |
| `runs/v2_*`                                                                                  | Raw `.jsonl` and `_summary.json` logs for `v2` (`scratch` & `eval`)                                   | `openai/gpt-4o-mini-2024-07-18`, `groq/qwen/qwen3.8-27b`                                         | 2026-12-07              | `v2` evaluation                                                            |
| `runs/v3_*`                                                                                  | Raw `.jsonl` and `_summary.json` logs for `v3` (`scratch` & `eval`, plus partial Groq scratch `run1`) | `openai/gpt-4o-mini-2024-07-18`, `openrouter/qwen/qwen3.8-27b`                                   | 2026-12-07              | `v3` evaluation (provider switch)                                          |
| `runs/v4_*`                                                                                  | Raw `.jsonl` and `_summary.json` logs for `v4` (`scratch` & `eval`)                                   | `openai/gpt-4o-mini-2024-07-18`, `openrouter/qwen/qwen3.8-27b`                                   | 2026-12-07              | `v4` evaluation                                                            |
| `runs/v5_*`                                                                                  | Raw `.jsonl` and `_summary.json` logs for `v5` (`scratch` & `eval`)                                   | `openai/gpt-4o-mini-2024-07-18`, `openrouter/qwen/qwen3.8-27b`                                   | 2026-12-07              | `v5` evaluation (compression ablation)                                     |
| [`experiment_log.md`](experiment_log.md)                                                     | Cumulative log of prompt changes, scratch verdicts, eval metrics, and regressions                     | Markdown log                                                                                     | 2026-12-07              | Experiment tracking                                                        |
| [`data/ai_logs/01_vscode_gemini_2026-12-03.md`](data/ai_logs/01_vscode_gemini_2026-12-03.md) | Full unedited AI conversation export                                                                  | Antigravity (VS Code) — Gemini                                                                   | 2026-12-03              | AI chat log: setup, debugging, DB tools, pricing, eval/scratch methodology |
| [`data/ai_logs/02_vscode_gemini_2026-12-07.md`](data/ai_logs/02_vscode_gemini_2026-12-07.md) | Full unedited AI conversation export                                                                  | Antigravity (VS Code) — Gemini                                                                   | 2026-12-07              | AI chat log: `v1` freeze, `v4` rule design, repo/Git review, `experiment_log.md`/`README.md` updates, `v5` regression analysis |
| [`data/ai_logs/README.md`](data/ai_logs/README.md)                                           | Index of AI conversation logs for the AI logs submission archive                                      | Markdown index                                                                                   | 2026-12-03 – 2026-12-07 | AI chat logs index                                                         |
| [`.gitignore`](.gitignore)                                                                   | Git ignore rules (excludes `.env`, `.env.local`, Python caches, etc.)                                 | Git config                                                                                       | 2026-11-28 – 2026-12-07 | Repository config & secret exclusion                                       |

---

## Run Log, Models & Environment

### Tool & Harness Versions

- **Python:** `3.11.9`
- **Packages:** `openai==3.28.0`, `pydantic==2.14.0`, `sqlglot==30.37.0`, `python-dotenv==1.2.4`

### Models, Providers & Settings

All runs use identical inference parameters configured in [`src/app.py`](src/app.py):

- `temperature = 0.0`
- `top_p = 1.0`
- `max_tokens = 512`
- `response_format = {"type": "json_object"}`

| Provider     | Model ID                 | Configured Pricing (`MODEL_PRICING`, per 1M tokens) | Used In                        |
| :----------- | :----------------------- | :-------------------------------------------------- | :----------------------------- |
| `openai`     | `gpt-4o-mini-2024-07-18` | `$0.15` input / `$0.60` output                      | `v0`–`v5` (`scratch` & `eval`) |
| `groq`       | `qwen/qwen3.8-27b`       | Free tier (`$0.00`)                                 | `v0`–`v2` (`scratch` & `eval`) |
| `openrouter` | `qwen/qwen3.8-27b`       | `$0.035` input / `$1.50` output                     | `v3`–`v5` (`scratch` & `eval`) |

**Runs per condition:**

- `scratch`: 1 run (except `v2`/`v3` where multi-run scratch checks were also recorded).
- `eval`: 3 runs per `(prompt_version, model)`, scored by majority vote (`>= 2/3`) to handle run-to-run variation.

---

## Dataset & Schema

The database ([`data/receipts.db`](data/receipts.db)) is generated by [`data/generate_db.py`](data/generate_db.py) with `random.seed(42)` covering 2025:

| Table        | Rows | Columns                                                                                  |
| :----------- | ---: | :--------------------------------------------------------------------------------------- |
| `categories` |    8 | `id`, `name`                                                                             |
| `merchants`  |   20 | `id`, `name`, `city`, `default_category_id`                                              |
| `receipts`   |  120 | `id`, `merchant_id`, `purchase_date`, `total_amount`, `is_refund`, `original_receipt_id` |
| `line_items` |  360 | `id`, `receipt_id`, `category_id`, `item_name`, `quantity`, `unit_price`, `line_total`   |

**Built-in domain traps:**

- **Refunds (`is_refund = 1`):** 15 of the 120 receipts are refunds (25 line items) storing **negative** `total_amount` and `line_total` values and linking to `original_receipt_id`.
- **Cross-category line items:** 20% of line items intentionally differ from `merchants.default_category_id`, so category-level spending queries must join on `line_items.category_id`.

**Frozen question splits** ([`data/questions.json`](data/questions.json), [`data/reference_sql.json`](data/reference_sql.json)):

- **Evaluation set (`eval`):** 50 questions (40 `normal`, 10 `hard`), frozen at `eval-frozen`.
- **Scratch set (`scratch`):** 8 independent questions (6 `normal`, 2 `hard`), used strictly for informal prompt checks.

---

## Validation Guardrails & Matching Rules

### Validation & Fallback ([`src/app.py`](src/app.py))

1. **Schema check:** Parses model output with Pydantic `SQLResponse` (`answerable: bool`, `sql: Optional[str]`, `reasoning: str`). When `answerable` is `false`, `sql` must be `null`.
2. **SQL AST check (`validate_sql`):** Parses `sql` using `sqlglot` (`read="sqlite"`), allowing only a single `SELECT` statement (`exp.Select`) and verifying all tables belong to `SCHEMA_COLUMNS` (or CTEs) and all columns belong to `ALL_COLUMNS` (or aliases / `*`).
3. **Read-only execution (`run_readonly_sql`):** Opens `file:.../data/receipts.db?mode=ro` in read-only URI mode with a `1.0s` timeout via `set_progress_handler`.
4. **Error-feedback fallback (`ask`):** On any first-pass validation or execution error, runs one retry sending back the raw output and exact error message. First-pass failures and fallback fixes are logged separately.

### Evaluation & Matching ([`src/evaluate.py`](src/evaluate.py))

- **Unanswerable questions:** Correct iff `answerable is False`, `sql is None`, and `status == "ok"`.
- **Answerable questions (`results_match`):** Numeric cells match within `±0.01` (`NULL` and `0.0` within `±0.01` are treated as equivalent for empty `SUM`); string cells match after `.strip()`; row ordering is enforced only when `order_sensitive` is `true`.
- **API resilience (`ask_with_retry`):** Up to 4 attempts with `10s * (attempt + 1)` linear backoff on `RateLimitError`, `APIConnectionError`, and `APITimeoutError`.

---

## Setup & Usage

Install dependencies:

```bash
pip install openai==3.28.0 pydantic==2.14.0 sqlglot==30.37.0 python-dotenv==1.2.4
```
