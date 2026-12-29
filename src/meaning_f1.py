"""F1 by meaning (F1m, FIX_LOG M87): F1 where a task counts as right when the coverage judge says it performs a
reference step (same action, maybe in other words), not when its label looks similar. No LLM call; it reads the
saved coverage records (scripts/final_coverage.py or scripts/final_coverage_claude.py) and the target-step judge's
records (scripts/final_judge.py).

For one generated model:
  recall    = (reference steps covered + target step present) / (reference steps, + 1 on a variant)
  precision = (tasks that cover a reference step, or are the judge's target-step task) / generated tasks
  f1m       = 2 * precision * recall / (precision + recall)
Other legal tasks count as errors (strict for C3). A model without a usable model ("no usable model") scores 0.
A task that covers two reference steps is counted once in precision.

Used by src/evaluate_final.py when "f1m" is a primary metric (Gemma study, docs/prereg_gemma_analysis_17dec.md).
Run alone, it writes the per-model rows of any study:

    .venv\\Scripts\\python.exe -m src.meaning_f1
"""

import json

import pandas as pd

from src.config import load_config
from src.final_cases import load_key


def normal(text: str) -> str:
    return " ".join(str(text).split()).casefold()


def meaning_f1(coverage_record: dict, judge_record: dict | None) -> dict:
    """Precision, recall and F1m of one model. judge_record is None on a base (no expected step)."""
    if coverage_record["check"] != "ok":
        return {"meaning_precision": 0.0, "meaning_recall": 0.0, "f1m": 0.0, "n_generated_tasks": 0}
    tasks = coverage_record["tasks"]
    steps = coverage_record["reference_steps"]
    covering = coverage_record["covering_task"]
    numbers = {e["step"]: e.get("task") for e in ((coverage_record["answer"] or {}).get("steps") or [])}
    right = {numbers[n] for n, task in enumerate(covering, start=1) if task is not None and n in numbers}
    covered = sum(task is not None for task in covering)
    present = 0
    if judge_record is not None:
        present = int(bool(judge_record["present"]))
        if present:   # the judge's task name, matched as scripts/final_judge.py's code check does (spaces, case)
            named = normal(judge_record["answer"]["task"])
            right.add(next(n for n, task in enumerate(tasks, start=1) if normal(task) == named))
    recall = (covered + present) / (len(steps) + (1 if judge_record is not None else 0))
    precision = len(right) / len(tasks) if tasks else 0.0
    f1m = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {"meaning_precision": precision, "meaning_recall": recall, "f1m": f1m, "n_generated_tasks": len(tasks)}


def load_records(directory, run_id: str) -> dict:
    path = directory / f"{run_id}.json"
    if not path.exists():
        raise ValueError(f"{path} is missing")
    return json.loads(path.read_text(encoding="utf-8"))["records"]


def table(config: dict) -> pd.DataFrame:
    """One row per run x condition x case of final_run.evaluation (the active study)."""
    from scripts.final_coverage import coverage_dir
    from scripts.final_judge import judge_dir
    key, ev = load_key(config), config["final_run"]["evaluation"]
    rows = []
    for run_id in ev["runs"]:
        coverage, judged = load_records(coverage_dir(config), run_id), load_records(judge_dir(config), run_id)
        for condition in ev["conditions"]:
            for cid in key["case_ids"]:
                variant = key["items"][cid]["kind"] == "variant"
                scores = meaning_f1(coverage[f"{condition}/{cid}"], judged[f"{condition}/{cid}"] if variant else None)
                rows.append({"run_id": run_id, "condition": condition, "case_id": cid,
                             "case_kind": key["items"][cid]["kind"]} | scores)
    return pd.DataFrame(rows)


def main(config: dict | None = None) -> pd.DataFrame:
    from src.final_rq2_complexity import output_dir
    config = config or load_config()
    try:
        rows = table(config)
    except ValueError as e:
        raise SystemExit(f"Not computed: {e}")
    out = output_dir(config)
    out.mkdir(parents=True, exist_ok=True)
    rows.to_csv(out / "meaning_f1_rows.csv", index=False)
    means = rows.groupby(["case_kind", "condition", "case_id"])["f1m"].mean().groupby(["case_kind", "condition"]).mean()
    print(f"{len(rows)} rows saved in {out / 'meaning_f1_rows.csv'}\n\nF1m, mean of case means:\n{means.round(3)}")
    return rows


if __name__ == "__main__":
    main()
