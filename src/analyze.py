# src/analyze.py
import argparse
import json
from collections import defaultdict
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
RUNS_DIR = BASE_DIR / "runs"


def load_summaries(version: str, split: str = "eval", provider: str | None = None) -> list[dict]:
    files = sorted(RUNS_DIR.glob(f"{version}_{split}_*_summary.json"))
    summaries = [json.loads(f.read_text(encoding="utf-8")) for f in files]
    if provider:
        summaries = [s for s in summaries if s["provider"] == provider]
    return summaries


def load_run1_records(summary: dict) -> list[dict]:
    jsonl_path = RUNS_DIR / summary["run_summaries"][0]["jsonl_file"]
    return [
        json.loads(line)
        for line in jsonl_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def inspect_version(version: str, split: str, show_details: bool, provider: str | None = None) -> None:
    summaries = load_summaries(version, split, provider)
    if not summaries:
        print(f"No {version} ({split}) summary files found in runs/.")
        return

    print(f"\n================ {version.upper()} ({split}) SUMMARY ================")
    for s in summaries:
        runs = s["runs"]
        maj_thresh = (runs // 2) + 1
        avg_first = sum(r["first_pass_acc"] for r in s["run_summaries"]) / runs
        avg_final = sum(r["final_acc"] for r in s["run_summaries"]) / runs
        total_fb_fixed = sum(r["fixed_by_fallback"] for r in s["run_summaries"])
        total_val_err = sum(r["first_pass_validation_errors"] for r in s["run_summaries"])

        print(f"\nModel: {s['provider']}/{s['model']} (git: {s['git_commit']})")
        print(
            f"  Majority accuracy (>={maj_thresh}/{runs}): "
            f"{s['majority_correct_count']}/{s['total_questions']} ({s['majority_acc']}%) | "
            f"Normal: {s['normal_majority']} | Hard: {s['hard_majority']}"
        )
        print(
            f"  Avg 1st-pass: {avg_first:.1f}% | Avg final: {avg_final:.1f}% | "
            f"Fixed by fallback: {total_fb_fixed} | 1st-pass validation errors: {total_val_err}"
        )
        print(
            f"  Unstable questions ({len(s['unstable_questions'])}): "
            f"{s['unstable_questions'] or 'none'}"
        )
        print(
            f"  Tokens: {s['total_input_tokens']} in / {s['total_output_tokens']} out | "
            f"Total cost: ${s['total_cost_usd']:.4f}"
        )

        # Per-topic breakdown based on majority vote
        records = load_run1_records(s)
        by_topic = defaultdict(lambda: [0, 0])  # [correct, total]
        failed_ids = []
        for rec in records:
            qid = rec["id"]
            ok = s["per_question_scores"][qid] >= maj_thresh
            by_topic[rec["topic"]][1] += 1
            if ok:
                by_topic[rec["topic"]][0] += 1
            else:
                failed_ids.append(qid)

        print("  Majority accuracy by topic:")
        for topic, (ok_cnt, tot) in sorted(by_topic.items()):
            mark = " <-- WEAK" if ok_cnt < tot else ""
            print(f"    - {topic:22s}: {ok_cnt:2d}/{tot:<2d}{mark}")

        print(f"  Failed questions ({len(failed_ids)}): {', '.join(failed_ids) if failed_ids else 'none'}")

        if show_details and failed_ids:
            print("\n  --- Failed question details (from Run 1) ---")
            rec_map = {r["id"]: r for r in records}
            for qid in failed_ids:
                r = rec_map[qid]
                sql = r["parsed"]["sql"] if r.get("parsed") else None
                ans = r["parsed"]["answerable"] if r.get("parsed") else None
                print(f"  [{qid} | {r['topic']} | score: {s['per_question_scores'][qid]}/{runs}] {r['question']}")
                print(f"    Status: {r['status']} | answerable={ans} | SQL: {sql}")
                print(f"    Model result: {str(r['result'])[:120]}")
                print(f"    Ref result:   {str(r['ref_result'])[:120]}")


def compare_versions(v_old: str, v_new: str, split: str, provider: str | None = None) -> None:
    old_map = {s["model"]: s for s in load_summaries(v_old, split, provider)}
    new_map = {s["model"]: s for s in load_summaries(v_new, split, provider)}

    print(f"\n================ COMPARISON: {v_old} -> {v_new} ({split}) ================")
    for model in sorted(set(old_map) & set(new_map)):
        s_old, s_new = old_map[model], new_map[model]
        t_old = (s_old["runs"] // 2) + 1
        t_new = (s_new["runs"] // 2) + 1

        fixed, regressed = [], []
        for qid in s_old["per_question_scores"]:
            ok_old = s_old["per_question_scores"][qid] >= t_old
            ok_new = s_new["per_question_scores"][qid] >= t_new
            if not ok_old and ok_new:
                fixed.append(qid)
            elif ok_old and not ok_new:
                regressed.append(qid)

        diff_acc = s_new["majority_acc"] - s_old["majority_acc"]
        prov_info = (
            s_new["provider"]
            if s_old["provider"] == s_new["provider"]
            else f"{s_old['provider']} -> {s_new['provider']}"
        )
        print(f"\nModel: {model} ({prov_info})")
        print(f"  Accuracy: {s_old['majority_acc']}% -> {s_new['majority_acc']}% ({diff_acc:+.2f} pp)")
        print(f"  Fixed ({len(fixed)}): {', '.join(fixed) if fixed else 'none'}")
        print(f"  REGRESSED ({len(regressed)}): {', '.join(regressed) if regressed else 'none'}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Analyze Text-to-SQL evaluation runs")
    parser.add_argument("--version", help="Inspect a single prompt version (e.g. v0)")
    parser.add_argument("--compare", nargs=2, metavar=("OLD", "NEW"), help="Compare two versions (e.g. v0 v1)")
    parser.add_argument("--split", default="eval", choices=["eval", "scratch"])
    parser.add_argument("--provider", choices=["openai", "groq", "openrouter"], default=None, help="Filter by provider")
    parser.add_argument("--details", action="store_true", help="Print detailed output for failed questions")
    args = parser.parse_args()

    if args.version:
        inspect_version(args.version, args.split, args.details, args.provider)
    if args.compare:
        compare_versions(args.compare[0], args.compare[1], args.split, args.provider)


if __name__ == "__main__":
    main()