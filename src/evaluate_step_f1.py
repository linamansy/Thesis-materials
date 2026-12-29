"""Exploratory Score 1: F1 that counts a correct legal step (docs/explore_rq2_rq3_22nov.md, section "Score 1";
FIX_LOG M64). No LLM call. Added after the final results were seen; it does not replace the frozen F1.

Why: each variant reference holds the expected legal step as one task named exactly like key.json expected_step.
The label matcher (threshold 0.75) rarely accepts the generator's wording of that step (found in 1-3 of 42 models,
the judge in 10-34), so a model that HAS the step gets one extra task and one missing task.

Rule, per run, condition and case (same scored model as the main evaluation: valid file or rescued copy; else 0):
  bases     plain F1 against the reference (nothing changes: there is no expected step)
  variants  the reference task named like expected_step is taken out of the matching.
            judge "present" (results/final/target_steps, the task it named): that task counts as the match for the
            expected step (+1 matched) and the other generated tasks are matched to the rest of the reference.
            judge "not present": all generated tasks are matched to the rest; the expected step counts as missing.
  step_precision = matched / generated tasks, step_recall = matched / reference tasks, step_f1 from both.

Output in final_run.evaluation.extra_analyses.output_dir:
  step_f1_evaluation.csv   one row per run x condition x case
  step_f1_summary.csv      per condition: mean of case means (all 27, bases, variants), with the frozen f1 beside it
  step_f1_effects.csv      C3 vs C1, C3 vs C2, C2 vs C1: median paired difference, bootstrap 95% CI, rank-biserial,
                           UNCORRECTED Wilcoxon p (exploratory)

    .venv\\Scripts\\python.exe -m src.evaluate_step_f1
"""

import json

import pandas as pd

from scripts.final_judge import judge_dir, normal
from src.bpmn_graph import BPMNGraph
from src.config import load_config, project_path
from src.evaluate_base_process import scored_task_map
from src.evaluate_study2 import results_path
from src.final_cases import load_key
from src.final_rq2_complexity import output_dir
from src.statistics import Analysis, case_means

PAIRS = (("C3", "C1"), ("C3", "C2"), ("C2", "C1"))


def step_scores(generated: dict[str, str] | None, reference: dict[str, str], expected: str | None,
                judged_task: str | None, matcher) -> dict:
    """Score 1 of one model. expected: the variant's expected step (None for a base); judged_task: the task the judge
    named when it said "present" (None otherwise)."""
    n_ref = len(reference)
    if generated is None:
        return {"n_generated_tasks": 0, "n_reference_tasks": n_ref, "n_matched": 0, "step_counted": 0,
                "step_precision": 0.0, "step_recall": 0.0, "step_f1": 0.0}
    rest_ref = dict(reference)
    if expected is not None:
        ids = [i for i, label in reference.items() if normal(label) == normal(expected)]
        if len(ids) != 1:
            raise ValueError(f"the reference has {len(ids)} tasks named like the expected step {expected!r}")
        del rest_ref[ids[0]]
    rest_gen, counted = dict(generated), 0
    if expected is not None and judged_task is not None:
        rest_gen = {i: label for i, label in generated.items() if normal(label) != normal(judged_task)}
        if len(rest_gen) == len(generated):
            raise ValueError(f"the judged task {judged_task!r} is not in the model")
        counted = 1
    n_matched = len(matcher.match(rest_gen, rest_ref)["matched"]) + counted
    precision = n_matched / len(generated) if generated else 0.0
    recall = n_matched / n_ref if n_ref else 0.0
    return {"n_generated_tasks": len(generated), "n_reference_tasks": n_ref, "n_matched": n_matched,
            "step_counted": counted, "step_precision": round(precision, 4), "step_recall": round(recall, 4),
            "step_f1": round(2 * precision * recall / (precision + recall), 4) if precision + recall else 0.0}


def evaluate(config: dict, matcher) -> pd.DataFrame:
    key = load_key(config)
    cases = project_path(config["final_run"]["cases_dir"])
    reference_file = config["paths"]["case_reference_file"]
    flows = config["evaluation"]["message_flows_as_order"]
    final = pd.read_csv(project_path(results_path(config["final_run"]["evaluation"]["output_dir"])) / "final_evaluation.csv",
                        dtype={"case_id": str}).set_index(["run_id", "condition", "case_id"])["f1"]
    references, rows = {}, []
    for run_id in config["final_run"]["evaluation"]["runs"]:
        judged = json.loads((judge_dir(config) / f"{run_id}.json").read_text(encoding="utf-8"))["records"]
        run_dir = project_path(config["final_run"]["runs_dir"]) / run_id
        for condition in config["final_run"]["evaluation"]["conditions"]:
            for cid in key["case_ids"]:
                item = key["items"][cid]
                generated = scored_task_map(run_dir / condition / cid, config)
                expected, task = None, None
                if item["kind"] == "variant":
                    record = judged.get(f"{condition}/{cid}")
                    if record is None:
                        raise ValueError(f"{run_id} {condition}/{cid} has no judge record")
                    expected = item["expected_step"]
                    task = (record["answer"] or {}).get("task") if record["present"] else None
                if cid not in references:
                    graph = BPMNGraph.from_file(cases / cid / reference_file, flows)
                    references[cid] = {i: label.strip() for i, label in graph.task_labels().items()}
                rows.append({"run_id": run_id, "condition": condition, "case_id": cid, "case_kind": item["kind"],
                             "f1": final.get((run_id, condition, cid))}
                            | step_scores(generated, references[cid], expected, task, matcher))
    return pd.DataFrame(rows)


def scopes(table: pd.DataFrame) -> list[tuple[str, pd.DataFrame]]:
    return [("all", table), ("base", table[table["case_kind"] == "base"]),
            ("variant", table[table["case_kind"] == "variant"])]


def summary(table: pd.DataFrame, config: dict) -> pd.DataFrame:
    s, conditions = config["statistics"], config["final_run"]["evaluation"]["conditions"]
    rows = []
    for scope, sub in scopes(table):
        for condition in conditions:
            row = {"cases": scope, "condition": condition, "n_cases": int(sub["case_id"].nunique())}
            for metric in ("step_f1", "f1", "step_precision", "step_recall"):
                row[metric] = round(case_means(sub, metric, [condition], s["round_decimals"])[condition].mean(), 4)
            rows.append(row)
    return pd.DataFrame(rows)


def effects(table: pd.DataFrame, config: dict) -> pd.DataFrame:
    s, conditions = config["statistics"], config["final_run"]["evaluation"]["conditions"]
    rows = []
    for scope, sub in scopes(table):
        analysis = Analysis(sub, s, conditions)
        means = case_means(sub, "step_f1", conditions, s["round_decimals"])
        rows += [{"cases": scope} | analysis.comparison_row(means, "step_f1", a, b, "exploratory") for a, b in PAIRS]
    return pd.DataFrame(rows)


def main(config: dict | None = None, matcher=None) -> dict:
    config = config or load_config()
    if matcher is None:
        from src.task_matcher import TaskMatcher
        ev = config["evaluation"]
        matcher = TaskMatcher(ev["embedding_model"], ev["similarity_threshold"])
    try:
        table = evaluate(config, matcher)
    except ValueError as e:
        raise SystemExit(f"Not evaluated: {e}")
    out = output_dir(config)
    out.mkdir(parents=True, exist_ok=True)
    tables = {"step_f1_evaluation.csv": table, "step_f1_summary.csv": summary(table, config),
              "step_f1_effects.csv": effects(table, config)}
    for name, frame in tables.items():
        frame.to_csv(out / name, index=False)
    print(f"Evaluated {len(table)} rows. Saved in {out}")
    for name in ("step_f1_summary.csv", "step_f1_effects.csv"):
        print(f"\n=== {name} ===")
        print(tables[name].round(4).to_string(index=False))
    return {"table": table, **tables}


if __name__ == "__main__":
    main()
