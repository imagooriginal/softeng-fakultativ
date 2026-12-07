# Engineering an LLM Feature Like Software — Text-to-SQL (Receipts)

**Course:** Szoftvertechnológia (BMEVIMIAB04, 2026/27/1)  
**Assignment:** 23g — Engineering an LLM feature like software (Text-to-SQL, receipts)  
**Author:** Gonda Zoltán Sebestyén

This repository investigates whether treating LLM prompts like software—versioning them in Git, testing against a frozen evaluation set, and validating structured outputs—catches regressions that informal prompt editing misses.

---

## File Manifest (What Each File Is)

| File | What It Is | Tool & Model | Date | Part of the Work |
| :--- | :--- | :--- | :--- | :--- |
| [`data/generate_db.py`](data/generate_db.py) | Deterministic synthetic receipt DB generator (`seed=42`) | Python 3.11.9 (`sqlite3`) | 2026-12-03 | Synthetic data generation |
| [`data/receipts.db`](data/receipts.db) | Generated SQLite receipt database (frozen) | SQLite (via `generate_db.py`) | 2026-12-03 | Frozen read-only database |
| [`data/questions.json`](data/questions.json) | 50 `eval` + 8 `scratch` English questions | Manually authored (frozen at `eval-frozen`) | 2026-12-03 | Evaluation & scratch sets |
| [`data/reference_sql.json`](data/reference_sql.json) | Ground-truth SQL queries, `answerable`, `order_sensitive` flags | Manually authored & verified | 2026-12-03 | Ground-truth SQL labels |
| [`prompts/text_to_sql.txt`](prompts/text_to_sql.txt) | Versioned Text-to-SQL system prompt (`eval-frozen`, `prompt-v1`..`prompt-v4`) | Git-versioned prompt | 2026-12-03 – 2026-12-07 | Prompt engineering (`v0`–`v4`) |
| [`src/app.py`](src/app.py) | Core feature: API client, Pydantic + `sqlglot` validation, RO SQLite execution, 1-turn fallback | Python 3.11.9 (`openai==3.28.0`, `pydantic==2.14.0`, `sqlglot==30.37.0`, `python-dotenv==1.2.4`) | 2026-12-03 – 2026-12-07 | Core Text-to-SQL feature & guardrails |
| [`src/verify_refs.py`](src/verify_refs.py) | Reference SQL verification script against `receipts.db` | Python 3.11.9 (`sqlite3`) | 2026-12-03 | Ground-truth label verification |
| [`src/evaluate.py`](src/evaluate.py) | Evaluation harness (multi-run majority voting, token/cost logging, JSONL/JSON output) | Python 3.11.9 (`src/app.py`) | 2026-12-07 | Multi-run evaluation & logging |
| [`src/analyze.py`](src/analyze.py) | Per-version accuracy breakdown and version-to-version regression diffing | Python 3.11.9 | 2026-12-07 | Accuracy & regression analysis |
| `runs/v0_*` | Raw `.jsonl` and `_summary.json` logs for `v0` (`scratch` & `eval`) | `openai/gpt-4o-mini-2024-07-18`, `groq/qwen/qwen3.8-27b` | 2026-12-07 | `v0` baseline evaluation |
| `runs/v1_*` | Raw `.jsonl` and `_summary.json` logs for `v1` (`scratch` & `eval`) | `openai/gpt-4o-mini-2024-07-18`, `groq/qwen/qwen3.8-27b` | 2026-12-07 | `v1` evaluation |
| `runs/v2_*` | Raw `.jsonl` and `_summary.json` logs for `v2` (`scratch` & `eval`) | `openai/gpt-4o-mini-2024-07-18`, `groq/qwen/qwen3.8-27b` | 2026-12-07 | `v2` evaluation |
| `runs/v3_*` | Raw `.jsonl` and `_summary.json` logs for `v3` (`scratch` & `eval`, plus partial Groq scratch `run1`) | `openai/gpt-4o-mini-2024-07-18`, `openrouter/qwen/qwen3.8-27b` | 2026-12-07 | `v3` evaluation (provider switch) |
| `runs/v4_*` | Raw `.jsonl` and `_summary.json` logs for `v4` (`scratch` & `eval`) | `openai/gpt-4o-mini-2024-07-18`, `openrouter/qwen/qwen3.8-27b` | 2026-12-07 | `v4` evaluation |
| [`experiment_log.md`](experiment_log.md) | Cumulative log of prompt changes, scratch verdicts, eval metrics, and regressions | Markdown log | 2026-12-07 | Experiment tracking |
| [`data/ai_logs/01_vscode_gemini_2026-12-03.md`](data/ai_logs/01_vscode_gemini_2026-12-03.md) | Full unedited AI conversation export | Antigravity (VS Code) — Gemini | 2026-12-03 | AI chat log: setup, debugging, DB tools, pricing, eval/scratch methodology |
| [`data/ai_logs/README.md`](data/ai_logs/README.md) | Index of AI conversation logs for the AI logs submission archive | Markdown index | 2026-12-03 – 2026-12-07 | AI chat logs index |
| [`.gitignore`](.gitignore) | Git ignore rules (excludes `.env`, `.env.local`, Python caches, etc.) | Git config | 2026-11-28 – 2026-12-07 | Repository config & secret exclusion |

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

| Provider | Model ID | Configured Pricing (`MODEL_PRICING`, per 1M tokens) | Used In |
| :--- | :--- | :--- | :--- |
| `openai` | `gpt-4o-mini-2024-07-18` | `$0.15` input / `$0.60` output | `v0`–`v4` (`scratch` & `eval`) |
| `groq` | `qwen/qwen3.8-27b` | Free tier (`$0.00`) | `v0`–`v2` (`scratch` & `eval`) |
| `openrouter` | `qwen/qwen3.8-27b` | `$0.035` input / `$1.50` output | `v3`–`v4` (`scratch` & `eval`) |

**Runs per condition:**
- `scratch`: 1 run (except `v2`/`v3` where multi-run scratch checks were also recorded).
- `eval`: 3 runs per `(prompt_version, model)`, scored by majority vote (`>= 2/3`) to handle run-to-run variation.

---

## Dataset & Schema

The database ([`data/receipts.db`](data/receipts.db)) is generated by [`data/generate_db.py`](data/generate_db.py) with `random.seed(42)` covering 2025:

| Table | Rows | Columns |
| :--- | ---: | :--- |
| `categories` | 8 | `id`, `name` |
| `merchants` | 20 | `id`, `name`, `city`, `default_category_id` |
| `receipts` | 120 | `id`, `merchant_id`, `purchase_date`, `total_amount`, `is_refund`, `original_receipt_id` |
| `line_items` | 360 | `id`, `receipt_id`, `category_id`, `item_name`, `quantity`, `unit_price`, `line_total` |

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

Create `.env.local` in the repository root (gitignored, loaded automatically by [`src/app.py`](src/app.py)):

```env
OPENAI_API_KEY=...
GROQ_API_KEY=...
OPENROUTER_API_KEY=...
```

Common commands:

```bash
# 1. Verify reference SQL queries against receipts.db
python src/verify_refs.py

# 2. Single-question smoke test
python src/app.py

# 3. Run scratch check (1 run) or full evaluation (3 runs)
python -u src/evaluate.py --version v4 --split scratch --provider openai --model gpt-4o-mini-2024-07-18 --runs 1
python -u src/evaluate.py --version v4 --split eval --provider openai --model gpt-4o-mini-2024-07-18 --runs 3
python -u src/evaluate.py --version v4 --split eval --provider openrouter --model qwen/qwen3.8-27b --runs 3 --sleep 1.0

# 4. Inspect results and compare prompt versions
python -u src/analyze.py --version v4 --split eval --details
python -u src/analyze.py --version v4 --split eval --provider openrouter --details
python -u src/analyze.py --compare v3 v4 --split eval

# 5. Re-generate the synthetic database (optional — frozen for the experiment)
python data/generate_db.py
```

---

## Prompt Version History

All prompt versions are frozen in Git on [`prompts/text_to_sql.txt`](prompts/text_to_sql.txt) (see [`experiment_log.md`](experiment_log.md) for detailed observations):

| Version | Git Tag | Commit | Summary |
| :--- | :--- | :--- | :--- |
| `v0` | `eval-frozen` | `4d5dc0f` | Baseline prompt; frozen `eval` (50) and `scratch` (8) sets |
| `v1` | `prompt-v1` | `714992f` | Structured role, database context (`is_refund`, reference date), and SQLite instructions |
| `v2` | `prompt-v2` | `5ed8693` | Added 4 general few-shot examples |
| `v3` | `prompt-v3` | `77e506b` | Stricter SQLite syntax, `COALESCE`/`ROUND` rules, missing-column rejection |
| `v4` | `prompt-v4` | `450a95f` | Explicit net spending and `is_refund` filtering rule |

_(Add `v5` here once the final prompt iteration is tagged and evaluated.)_

To inspect any frozen prompt version directly from Git:

```bash
git show prompt-v1:prompts/text_to_sql.txt
```
