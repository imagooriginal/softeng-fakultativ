# src/evaluate.py
import argparse
import json
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from openai import APIConnectionError, APITimeoutError, RateLimitError

from app import ask, run_readonly_sql

BASE_DIR = Path(__file__).resolve().parent.parent
QUESTIONS_PATH = BASE_DIR / "data" / "questions.json"
REFS_PATH = BASE_DIR / "data" / "reference_sql.json"
RUNS_DIR = BASE_DIR / "runs"


def get_git_commit() -> str:
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=BASE_DIR,
            text=True,
            stderr=subprocess.DEVNULL,
        ).strip()
    except Exception:
        return "unknown"


def is_number(val: Any) -> bool:
    return isinstance(val, (int, float)) and not isinstance(val, bool)


def cells_match(pred: Any, ref: Any, tol: float = 0.01) -> bool:
    if pred is None and ref is None:
        return True
    # Üres SUM miatti NULL és 0.0 egyenértékűsége
    if pred is None and is_number(ref) and abs(float(ref)) <= tol:
        return True
    if ref is None and is_number(pred) and abs(float(pred)) <= tol:
        return True
    if is_number(pred) and is_number(ref):
        return abs(float(pred) - float(ref)) <= tol
    if isinstance(pred, str) and isinstance(ref, str):
        return pred.strip() == ref.strip()
    return pred == ref


def rows_match(pred_row: tuple[Any, ...], ref_row: tuple[Any, ...]) -> bool:
    if len(pred_row) != len(ref_row):
        return False
    return all(cells_match(p, r) for p, r in zip(pred_row, ref_row))


def results_match(
    pred_rows: list[tuple[Any, ...]] | None,
    ref_rows: list[tuple[Any, ...]],
    order_sensitive: bool,
) -> bool:
    if pred_rows is None or len(pred_rows) != len(ref_rows):
        return False
    if order_sensitive:
        return all(rows_match(p, r) for p, r in zip(pred_rows, ref_rows))

    # Sorrendfüggetlen párosítás (±0.01 toleranciával is pontos)
    used = [False] * len(pred_rows)
    for r_row in ref_rows:
        found = False
        for i, p_row in enumerate(pred_rows):
            if not used[i] and rows_match(p_row, r_row):
                used[i] = True
                found = True
                break
        if not found:
            return False
    return True


def ask_with_retry(question: str, provider: str, model: str) -> dict[str, Any]:
    for attempt in range(4):
        try:
            return ask(question, provider=provider, model=model)
        except (RateLimitError, APIConnectionError, APITimeoutError) as e:
            if attempt == 3:
                raise
            wait = 10 * (attempt + 1)
            print(f"  [API limit/hálózati hiba: {type(e).__name__}, várakozás {wait}s...]")
            time.sleep(wait)
    raise RuntimeError("Váratlan hiba az ask_with_retry függvényben.")


def evaluate_item(
    q: dict[str, Any],
    ref: dict[str, Any],
    ref_rows: list[tuple[Any, ...]] | None,
    res: dict[str, Any],
) -> tuple[bool, bool, bool]:
    """Visszatér: (final_correct, first_pass_correct, fixed_by_fallback)."""
    if res["status"] != "ok" or res["parsed"] is None:
        return False, False, False

    parsed = res["parsed"]
    if not ref["answerable"]:
        final_correct = (parsed["answerable"] is False) and (parsed["sql"] is None)
    else:
        if not parsed["answerable"]:
            final_correct = False
        else:
            final_correct = results_match(
                res["result"], ref_rows or [], order_sensitive=ref["order_sensitive"]
            )

    first_pass_correct = final_correct and (not res["fallback_used"])
    fixed_by_fallback = final_correct and res["fallback_used"]
    return final_correct, first_pass_correct, fixed_by_fallback


def main() -> None:
    parser = argparse.ArgumentParser(description="Text-to-SQL kiértékelő script")
    parser.add_argument("--version", required=True, help="Prompt verzió (pl. v0, v1, ..., v5)")
    parser.add_argument("--split", choices=["scratch", "eval"], default="eval")
    parser.add_argument("--provider", choices=["openai", "groq", "openrouter"], required=True)
    parser.add_argument("--model", required=True, help="Pontos modellnév")
    parser.add_argument("--runs", type=int, default=1, help="Futtatások száma (evalhez: 3)")
    parser.add_argument("--sleep", type=float, default=0.0, help="Szünet másodpercben kérdések között (Groq-hoz pl. 2.0)")
    args = parser.parse_args()

    RUNS_DIR.mkdir(parents=True, exist_ok=True)
    questions = [
        q for q in json.loads(QUESTIONS_PATH.read_text(encoding="utf-8"))
        if q["split"] == args.split
    ]
    refs = {
        r["id"]: r
        for r in json.loads(REFS_PATH.read_text(encoding="utf-8"))
    }

    # Referencia eredmények előre kiszámítása
    ref_results: dict[str, list[tuple[Any, ...]] | None] = {}
    for q in questions:
        r = refs[q["id"]]
        ref_results[q["id"]] = run_readonly_sql(r["sql"]) if r["answerable"] else None

    git_commit = get_git_commit()
    safe_model = args.model.replace("/", "_").replace(":", "_")

    per_question_hits: dict[str, list[bool]] = {q["id"]: [] for q in questions}
    per_question_diff: dict[str, str] = {q["id"]: q["difficulty"] for q in questions}
    run_summaries = []
    grand_in_tok = 0
    grand_out_tok = 0
    grand_cost = 0.0

    for run_idx in range(1, args.runs + 1):
        out_file = RUNS_DIR / f"{args.version}_{args.split}_{args.provider}_{safe_model}_run{run_idx}.jsonl"
        print(f"\n=== {args.version} | {args.split} | {args.provider}/{args.model} | futás {run_idx}/{args.runs} ===")

        correct_final = 0
        correct_first = 0
        fixed_fb = 0
        val_errors_first = 0
        fallback_failed = 0
        run_in = 0
        run_out = 0
        run_cost = 0.0

        with out_file.open("w", encoding="utf-8") as f:
            for idx, q in enumerate(questions, start=1):
                qid = q["id"]
                ref = refs[qid]
                res = ask_with_retry(q["question"], provider=args.provider, model=args.model)

                final_ok, first_ok, fb_fixed = evaluate_item(q, ref, ref_results[qid], res)
                per_question_hits[qid].append(final_ok)

                correct_final += int(final_ok)
                correct_first += int(first_ok)
                fixed_fb += int(fb_fixed)
                val_errors_first += int(not res["first_pass_ok"])
                fallback_failed += int(res["status"] == "fallback_failed")
                run_in += res["input_tokens"]
                run_out += res["output_tokens"]
                run_cost += res["cost_usd"]

                record = {
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "git_commit": git_commit,
                    "prompt_version": args.version,
                    "split": args.split,
                    "run": run_idx,
                    "id": qid,
                    "difficulty": q["difficulty"],
                    "topic": q["topic"],
                    "expected_answerable": ref["answerable"],
                    "final_correct": final_ok,
                    "first_pass_correct": first_ok,
                    "fixed_by_fallback": fb_fixed,
                    "ref_result": ref_results[qid],
                    **res,
                }
                f.write(json.dumps(record, ensure_ascii=False) + "\n")

                tag = "OK" if final_ok else "FAIL"
                extra = " (fallback javította)" if fb_fixed else (f" ({res['status']})" if not final_ok else "")
                print(f"  [{idx:02d}/{len(questions)}] {qid} ({q['difficulty']}): {tag}{extra}")

                if args.sleep > 0 and idx < len(questions):
                    time.sleep(args.sleep)

        n = len(questions)
        grand_in_tok += run_in
        grand_out_tok += run_out
        grand_cost += run_cost

        summary = {
            "run": run_idx,
            "total": n,
            "first_pass_correct": correct_first,
            "first_pass_acc": round(correct_first / n * 100, 2),
            "final_correct": correct_final,
            "final_acc": round(correct_final / n * 100, 2),
            "fixed_by_fallback": fixed_fb,
            "first_pass_validation_errors": val_errors_first,
            "fallback_failed": fallback_failed,
            "input_tokens": run_in,
            "output_tokens": run_out,
            "cost_usd": round(run_cost, 6),
            "jsonl_file": out_file.name,
        }
        run_summaries.append(summary)
        print(
            f"--> Futás {run_idx}: 1. kör {correct_first}/{n} ({summary['first_pass_acc']}%) | "
            f"Végső {correct_final}/{n} ({summary['final_acc']}%) | "
            f"Fallback javított: {fixed_fb} | Validációs hiba (1. kör): {val_errors_first} | "
            f"Költség: ${summary['cost_usd']:.4f}"
        )

    # Többségi döntés és stabilitás (több futásnál)
    majority_threshold = (args.runs // 2) + 1
    majority_correct = [
        qid for qid, hits in per_question_hits.items()
        if sum(hits) >= majority_threshold
    ]
    unstable = {
        qid: f"{sum(hits)}/{args.runs}"
        for qid, hits in per_question_hits.items()
        if 0 < sum(hits) < args.runs
    }
    normal_ids = [qid for qid, d in per_question_diff.items() if d == "normal"]
    hard_ids = [qid for qid, d in per_question_diff.items() if d == "hard"]
    normal_maj = sum(1 for qid in normal_ids if qid in majority_correct)
    hard_maj = sum(1 for qid in hard_ids if qid in majority_correct)

    overall = {
        "prompt_version": args.version,
        "git_commit": git_commit,
        "split": args.split,
        "provider": args.provider,
        "model": args.model,
        "runs": args.runs,
        "total_questions": len(questions),
        "majority_correct_count": len(majority_correct),
        "majority_acc": round(len(majority_correct) / len(questions) * 100, 2),
        "normal_majority": f"{normal_maj}/{len(normal_ids)}",
        "hard_majority": f"{hard_maj}/{len(hard_ids)}",
        "unstable_questions": unstable,
        "per_question_scores": {qid: sum(hits) for qid, hits in per_question_hits.items()},
        "total_input_tokens": grand_in_tok,
        "total_output_tokens": grand_out_tok,
        "total_cost_usd": round(grand_cost, 6),
        "run_summaries": run_summaries,
    }

    summary_path = RUNS_DIR / f"{args.version}_{args.split}_{args.provider}_{safe_model}_summary.json"
    summary_path.write_text(json.dumps(overall, indent=2, ensure_ascii=False), encoding="utf-8")

    print("\n================ ÖSSZESÍTÉS ================")
    print(f"Verzió: {args.version} (git: {git_commit}) | Modell: {args.provider}/{args.model}")
    print(f"Többségi pontosság (>={majority_threshold}/{args.runs}): {len(majority_correct)}/{len(questions)} ({overall['majority_acc']}%)")
    print(f"  Normál: {overall['normal_majority']} | Nehéz: {overall['hard_majority']}")
    print(f"Instabil kérdések: {unstable if unstable else 'nincs'}")
    print(f"Összes token: {grand_in_tok} in / {grand_out_tok} out | Összköltség: ${overall['total_cost_usd']:.4f}")
    print(f"Összesítő mentve: {summary_path.relative_to(BASE_DIR)}")


if __name__ == "__main__":
    main()