"""Exploratory score: the NORMAL process, legal steps aside (docs/explore_base_process_22nov.md, FIX_LOG M63).
No LLM call. Added after the final results were seen; it does not replace the frozen results of src/evaluate_final.py.

Question: apart from legal steps, did each condition model the normal business process as well as C1?

For every run, condition and case (bases and variants):
  1. reference = the BASE reference model of the case (data/final_cases/<base>/reference.bpmn); a variant's legal
     step is therefore not in it
  2. all generated tasks are matched to it with the main evaluation's task matcher (one-to-one, threshold 0.75)
  3. the legal tasks come from scripts/final_legal_tasks.py (the classifier saw only the task names)
  4. only UNMATCHED tasks can be set aside: a task that matches a base task does a normal step and stays
       base_recall          matched / base reference tasks (does not depend on the classifier)
       base_precision       matched / (generated tasks - unmatched legal tasks)
       base_f1              from the two above
       base_precision_all   matched / generated tasks (nothing set aside), beside it
     A model that is neither valid nor rescued scores 0 (as in the main evaluation).

Output in final_run.evaluation.base_process.output_dir:
  base_process_evaluation.csv   one row per run x condition x case
  base_process_summary.csv      per condition: mean of case means (all 27, bases, variants)
  base_process_effects.csv      C3 vs C1, C3 vs C2, C2 vs C1: median paired difference, bootstrap 95% CI,
                                rank-biserial, UNCORRECTED Wilcoxon p (exploratory, no claim of significance)
  legal_check_sample.md         20 classifier decisions on unmatched tasks for Lina (seed: statistics.bootstrap_seed)

    .venv\\Scripts\\python.exe -m src.evaluate_base_process
"""

import argparse
import json
import random
import tempfile
from pathlib import Path

import pandas as pd

from scripts.final_judge import NO_MODEL, check_run_ids, normal
from scripts.final_legal_tasks import classifier_dir
from src.bpmn_graph import BPMNGraph
from src.config import load_config, project_path
from src.di_rescue import DIRescue
from src.evaluate_study2 import results_path
from src.final_cases import load_key
from src.statistics import Analysis, case_means

METRICS = ["base_f1", "base_recall", "base_precision", "base_precision_all"]
TESTED = ["base_f1", "base_recall", "base_precision"]
PAIRS = (("C3", "C1"), ("C3", "C2"), ("C2", "C1"))


def output_dir(config: dict) -> Path:
    return project_path(results_path(config["final_run"]["evaluation"]["base_process"]["output_dir"]))


def scored_task_map(case_dir: Path, config: dict) -> dict[str, str] | None:
    """{task id: label} of the model the main evaluation scores (valid file, or rescued copy); None if none.
    Same choice of file as scripts.final_judge.model_tasks."""
    paths = config["paths"]
    validation = json.loads((case_dir / paths["validation_file"]).read_text(encoding="utf-8"))
    if not validation.get("generation_succeeded"):
        return None
    generated = case_dir / paths["generated_bpmn_file"]
    with tempfile.TemporaryDirectory() as work:
        path = generated if validation.get("valid") else DIRescue().rescue(generated, Path(work))
        if path is None or not Path(path).exists():
            return None
        labels = BPMNGraph.from_file(path, config["evaluation"]["message_flows_as_order"]).task_labels()
    return {i: label.strip() for i, label in labels.items() if label and label.strip()}


def score(generated: dict[str, str] | None, reference: dict[str, str], legal: list[str], matcher) -> dict:
    """The base-process scores of one model (see the module text)."""
    if generated is None:
        return {"usable": False, "n_generated_tasks": 0, "n_reference_tasks": len(reference), "n_matched": 0,
                "n_extra_legal": 0, "n_extra_normal": 0, "base_recall": 0.0, "base_precision": 0.0,
                "base_f1": 0.0, "base_precision_all": 0.0, "extra_legal": [], "extra_normal": []}
    matching = matcher.match(generated, reference)
    legal_names = {normal(t) for t in legal}
    extra = [e["generated_label"] for e in matching["extra"]]
    extra_legal = [t for t in extra if normal(t) in legal_names]
    extra_normal = [t for t in extra if normal(t) not in legal_names]
    n_matched, n_generated = len(matching["matched"]), len(generated)
    kept = n_generated - len(extra_legal)
    recall = n_matched / len(reference) if reference else 0.0
    precision = n_matched / kept if kept else 0.0
    return {"usable": True, "n_generated_tasks": n_generated, "n_reference_tasks": len(reference),
            "n_matched": n_matched, "n_extra_legal": len(extra_legal), "n_extra_normal": len(extra_normal),
            "base_recall": round(recall, 4), "base_precision": round(precision, 4),
            "base_f1": round(2 * precision * recall / (precision + recall), 4) if precision + recall else 0.0,
            "base_precision_all": round(n_matched / n_generated, 4) if n_generated else 0.0,
            "extra_legal": extra_legal, "extra_normal": extra_normal}


def load_records(config: dict, run_id: str) -> dict:
    path = classifier_dir(config) / f"{run_id}.json"
    if not path.exists():
        raise ValueError(f"{path} is missing: run scripts.final_legal_tasks --runs {run_id} first (REAL RUN)")
    return json.loads(path.read_text(encoding="utf-8"))["records"]


def evaluate(config: dict, run_ids: list[str], matcher) -> tuple[pd.DataFrame, list[dict]]:
    """All rows, plus every unmatched task with its classifier decision (for the check sheet)."""
    key = load_key(config)
    cases = project_path(config["final_run"]["cases_dir"])
    reference_file = config["paths"]["case_reference_file"]
    flows = config["evaluation"]["message_flows_as_order"]
    references = {}
    rows, decisions = [], []
    for run_id in run_ids:
        records = load_records(config, run_id)
        run_dir = project_path(config["final_run"]["runs_dir"]) / run_id
        for condition in config["final_run"]["evaluation"]["conditions"]:
            for cid in key["case_ids"]:
                item = key["items"][cid]
                case_dir = run_dir / condition / cid
                if not (case_dir / config["paths"]["validation_file"]).exists():
                    if run_id.startswith(config["evaluation"]["smoke_run_prefix"]):
                        continue                            # a smoke run has only some cases
                    raise ValueError(f"{case_dir} is not finished")
                record = records.get(f"{condition}/{cid}")
                if record is None:
                    raise ValueError(f"{run_id} {condition}/{cid} has no classifier record (scripts.final_legal_tasks)")
                generated = scored_task_map(case_dir, config)
                names = None if generated is None else list(dict.fromkeys(generated.values()))
                if names != record["tasks"] and not (names == [] and record["check"] == "no tasks"):
                    raise ValueError(f"{run_id} {condition}/{cid}: the classified tasks are not the scored model's tasks")
                base = item["base"]
                if base not in references:
                    graph = BPMNGraph.from_file(cases / base / reference_file, flows)
                    references[base] = {i: label.strip() for i, label in graph.task_labels().items()}
                scores = score(generated, references[base], record["legal_tasks"], matcher)
                reasons = {normal(record["tasks"][s["number"] - 1]): s["reason"]
                           for s in ((record["answer"] or {}).get("legal_steps") or [])
                           if 1 <= s["number"] <= len(record["tasks"] or [])}
                for kind in ("extra_legal", "extra_normal"):
                    for task in scores[kind]:
                        decisions.append({"run_id": run_id, "condition": condition, "case_id": cid, "task": task,
                                          "legal": kind == "extra_legal", "reason": reasons.get(normal(task), ""),
                                          "all_tasks": record["tasks"]})
                rows.append({"run_id": run_id, "condition": condition, "case_id": cid, "case_kind": item["kind"],
                             "base": base, "classifier_check": record["check"],
                             "n_ignored_numbers": len(record["ignored_numbers"])}
                            | {k: v for k, v in scores.items() if k not in ("extra_legal", "extra_normal")}
                            | {"extra_legal": " | ".join(scores["extra_legal"]),
                               "extra_normal": " | ".join(scores["extra_normal"])})
    return pd.DataFrame(rows), decisions


def summary(table: pd.DataFrame, config: dict) -> pd.DataFrame:
    s, conditions = config["statistics"], config["final_run"]["evaluation"]["conditions"]
    rows = []
    for scope, sub in (("all", table), ("base", table[table["case_kind"] == "base"]),
                       ("variant", table[table["case_kind"] == "variant"])):
        for condition in conditions:
            row = {"cases": scope, "condition": condition, "n_cases": int(sub["case_id"].nunique())}
            for metric in METRICS + ["n_extra_legal", "n_extra_normal"]:
                row[metric] = round(case_means(sub, metric, [condition], s["round_decimals"])[condition].mean(), 4)
            rows.append(row)
    return pd.DataFrame(rows)


def effects(table: pd.DataFrame, config: dict) -> pd.DataFrame:
    s, conditions = config["statistics"], config["final_run"]["evaluation"]["conditions"]
    rows = []
    for scope, sub in (("all", table), ("base", table[table["case_kind"] == "base"]),
                       ("variant", table[table["case_kind"] == "variant"])):
        analysis = Analysis(sub, s, conditions)
        for metric in TESTED:
            means = case_means(sub, metric, conditions, s["round_decimals"])
            rows += [{"cases": scope} | analysis.comparison_row(means, metric, a, b, "exploratory") for a, b in PAIRS]
    return pd.DataFrame(rows)


def check_sheet(decisions: list[dict], size: int, seed: int) -> str:
    """A fixed random sample of classifier decisions on unmatched tasks; the condition is hidden at the bottom."""
    sample = random.Random(seed).sample(decisions, min(size, len(decisions)))
    lines = ["# Legal-task classifier: check sheet", "",
             "For each item: is the task a LEGAL step (meets a legal duty or right) or a NORMAL business step?",
             "Look only at the task name (the other tasks are there for context). Delete the word that does not apply",
             "on the `Lina:` line. The condition is in the grey line at the bottom; try not to look at it first.", ""]
    for n, d in enumerate(sample, start=1):
        verdict = "LEGAL" if d["legal"] else "NORMAL"
        lines += [f"## {n}. {d['task']}", "", f"Classifier: **{verdict}**" + (f" ({d['reason']})" if d["reason"] else ""),
                  "", "Other tasks of the model: " + "; ".join(t for t in d["all_tasks"] if t != d["task"]), "",
                  "Lina: right / wrong", "",
                  f"<sub>{d['run_id']} {d['condition']}/{d['case_id']}</sub>", ""]
    return "\n".join(lines)


def main(argv: list[str] | None = None, config: dict | None = None, matcher=None) -> dict:
    config = config or load_config()
    parser = argparse.ArgumentParser(description="Exploratory base-process score (no LLM call).")
    parser.add_argument("--runs", nargs="+", help="default: final_run.evaluation.runs")
    args = parser.parse_args(argv)
    run_ids = args.runs or list(config["final_run"]["evaluation"]["runs"])
    try:
        check_run_ids(config, run_ids)
        if matcher is None:
            from src.task_matcher import TaskMatcher
            ev = config["evaluation"]
            matcher = TaskMatcher(ev["embedding_model"], ev["similarity_threshold"])
        table, decisions = evaluate(config, run_ids, matcher)
    except ValueError as e:
        raise SystemExit(f"Not evaluated: {e}")
    out = output_dir(config)
    out.mkdir(parents=True, exist_ok=True)
    tables = {"base_process_evaluation.csv": table, "base_process_summary.csv": summary(table, config),
              "base_process_effects.csv": effects(table, config)}
    for name, frame in tables.items():
        frame.to_csv(out / name, index=False)
    bp = config["final_run"]["evaluation"]["base_process"]
    (out / "legal_check_sample.md").write_text(
        check_sheet(decisions, bp["check_sample_size"], config["statistics"]["bootstrap_seed"]), encoding="utf-8")
    pd.set_option("display.width", 250)
    pd.set_option("display.max_columns", 30)
    print(f"Evaluated {len(table)} rows. Saved in {out}")
    for name in ("base_process_summary.csv", "base_process_effects.csv"):
        print(f"\n=== {name} ===")
        print(tables[name].round(4).to_string(index=False).encode("ascii", "replace").decode("ascii"))
    return {"table": table, "decisions": decisions, **tables}


if __name__ == "__main__":
    main()
