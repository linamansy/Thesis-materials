"""Evaluation of the final run (docs/prereg_final_analysis_20nov.md): 27 descriptions of data/final_cases x C1/C2/C3 x
the runs final_run.evaluation.runs (final_rep1..3). Writes only into final_run.evaluation.output_dir (results/final).

Scoring = Study 1's Evaluator (src/evaluate.py), unchanged, on a COPY of the config pointing at the final run: the
final cases and their reference.bpmn, the final silver (final_run.silver_path), the final runs. Every Study 1 column
(validity, rescue, precision/recall/F1, behavioural similarity, extra and knowledge-traceable tasks, silver columns)
is computed exactly as before. Added columns:
  case_kind, base, group                 from key.json (base / variant; development / never_used)
  target_step_present                    variants: the judge's verdict (scripts/final_judge.py), 1 / 0; bases: empty
  target_step_check, target_step_task    the judge record's code check and the task it named
  target_step_similarity                 variants: best label-embedding similarity of the model's tasks to expected_step
  target_step_present_embedding          that similarity >= evaluation.similarity_threshold (old matcher, beside the judge)

Tables (statistics_tables): Study 1's building blocks (src/statistics.py), case means over the runs:
  primary   Holm over the planned two-sided Wilcoxon tests: evaluation.primary_metrics x evaluation.primary_pairs.
            Final study: target_step_present (14 variants) and f1 (27 cases), C3 vs C1 and C3 vs C2; C2 vs C1 effect
            sizes only (descriptive_pairs). Gemma study (docs/prereg_gemma_analysis_17dec.md): target_step_present
            and f1m (F1 by meaning, src/meaning_f1.py), C2 vs C1 and C3 vs C2; C3 vs C1 with an uncorrected p
            (secondary_pairs). Friedman per metric reported.
  secondary median paired difference + bootstrap CI (evaluation.secondary_effects_role "descriptive": no p; "secondary":
            uncorrected p): behavioural similarity, valid, precision, recall, target_step_present_embedding,
            requirement_coverage, precision_adjusted (silver, provisional); f1 too when it is not primary
  overapply bases only: n_extra_knowledge_traceable C3 vs C2, Wilcoxon, uncorrected; n_unjustified... beside it
  summary   per condition: means of the case means; failure types; judge checks

Gate (final_gate): every run complete (validation.json for every condition x case), every variant judged with the
frozen judge prompt, the final silver built on the frozen J2 file, the plan frozen (prereg_sha256 set and equal);
with f1m primary also a coverage record for every condition x case (scripts.final_coverage).
A smoke run (--smoke <run id>) skips the gate and the tests: it writes its evaluation and summary to
results/diagnostics/final_eval_<run id>/ only.

    .venv\\Scripts\\python.exe -m src.evaluate_final
    .venv\\Scripts\\python.exe -m src.evaluate_final --smoke smoke_final
"""

import argparse
import copy
import json
from pathlib import Path

import numpy as np
import pandas as pd

from src.config import load_config, project_path
from src.evaluate import Evaluator
from src.evaluate_study2 import results_path
from src.final_cases import lf_file_sha256, load_key
from src.run_folder import RunFolder
from src.statistics import Analysis, case_means, friedman_test, holm

SECONDARY = ["behavioral_similarity", "valid", "precision", "recall", "target_step_present_embedding",
             "requirement_coverage", "precision_adjusted"]
OVERAPPLY = "n_extra_knowledge_traceable"
OVERAPPLY_SILVER = "n_unjustified_knowledge_additions"


# ---------- config view and gate ----------

def primary_metrics(config: dict) -> list[tuple[str, str]]:
    """(metric, cases) pairs of the planned tests, e.g. ("target_step_present", "variant"), ("f1", "all")."""
    return [(metric, scope) for metric, scope in config["final_run"]["evaluation"]["primary_metrics"]]


def uses_f1m(config: dict) -> bool:
    return any(metric == "f1m" for metric, _ in primary_metrics(config))


def coverage_records(config: dict, run_id: str) -> dict:
    from scripts.final_coverage import coverage_dir
    path = coverage_dir(config) / f"{run_id}.json"
    return json.loads(path.read_text(encoding="utf-8"))["records"] if path.exists() else {}


def output_dir(config: dict, smoke: str | None = None) -> Path:
    if smoke:
        return project_path(results_path(f"results/diagnostics/final_eval_{smoke}"))
    return project_path(results_path(config["final_run"]["evaluation"]["output_dir"]))


def final_eval_view(config: dict, run_ids: list[str], out: Path) -> dict:
    """A copy of the config for the final evaluation; the config itself is never changed."""
    ev = config["final_run"]["evaluation"]
    view = copy.deepcopy(config)
    view["conditions"] = list(ev["conditions"])
    view["cases"]["ids"] = list(load_key(config)["case_ids"])
    view["statistics"]["runs"] = list(run_ids)
    view["paths"] |= {"cases": config["final_run"]["cases_dir"], "runs": config["final_run"]["runs_dir"],
                      "silver_reference": config["final_run"]["silver_path"],
                      "evaluation": str(out / "final_evaluation.csv"),
                      "evaluation_run_summary": str(out / "final_run_summary.csv"),
                      "evaluation_summary": str(out / "final_summary.csv"),
                      "evaluation_threshold_csv": str(out / "sensitivity/evaluation_threshold_{threshold}.csv"),
                      "evaluation_sensitivity_summary": str(out / "sensitivity/summary.csv"),
                      "evaluation_trace_csv": str(out / "sensitivity/trace_threshold_{threshold}.csv"),
                      "evaluation_trace_summary": str(out / "sensitivity/trace_summary.csv"),
                      "statistics_dir": str(out)}
    return view


def silver_problems(config: dict) -> list[str]:
    from scripts.final_retrieval import frozen_paths
    path = project_path(config["final_run"]["silver_path"])
    if not path.exists():
        return [f"the final silver {path} is not built yet (python -m src.build_silver_final)"]
    stored = json.loads(path.read_text(encoding="utf-8")).get("frozen_retrieval_sha256")
    if stored != lf_file_sha256(frozen_paths(config)[0]):
        return [f"the final silver {path} was built on another frozen retrieval file"]
    return []


def plan_problems(config: dict) -> list[str]:
    ev = config["final_run"]["evaluation"]
    problems = []
    for name, sha_key in (("prereg", "prereg_sha256"), ("judge_prompt", "judge_prompt_sha256")):
        if not ev[sha_key]:
            problems.append(f"final_run.evaluation.{sha_key} is empty: the analysis plan is not frozen yet")
        elif lf_file_sha256(project_path(ev[name])) != ev[sha_key]:
            problems.append(f"{ev[name]} differs from its frozen SHA-256 {ev[sha_key]}")
    return problems


def judge_records(config: dict, run_id: str) -> dict:
    from scripts.final_judge import judge_dir, settings
    path = judge_dir(config) / f"{run_id}.json"
    if not path.exists():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    if data["settings"] != settings(config):
        raise ValueError(f"{path} was made with other judge settings than the current ones")
    return data["records"]


def final_gate(config: dict) -> list[str]:
    """Every problem that stops the final evaluation (empty list = open)."""
    problems = plan_problems(config) + silver_problems(config)
    key = load_key(config)
    ev, paths = config["final_run"]["evaluation"], config["paths"]
    runs_dir = project_path(config["final_run"]["runs_dir"])
    for n, run_id in enumerate(ev["runs"], start=1):
        info_path = runs_dir / run_id / paths["run_info_file"]
        if not info_path.exists():
            problems.append(f"run {run_id} does not exist")
            continue
        if json.loads(info_path.read_text(encoding="utf-8")).get("repetition") != n:
            problems.append(f"run {run_id} is not repetition {n} in its run_info.json")
        try:
            records = judge_records(config, run_id)
        except ValueError as e:
            problems.append(str(e))
            records = {}
        coverage = coverage_records(config, run_id) if uses_f1m(config) else {}
        for condition in ev["conditions"]:
            for cid in key["case_ids"]:
                if not (runs_dir / run_id / condition / cid / paths["validation_file"]).exists():
                    problems.append(f"{run_id} {condition} {cid}: not generated")
                    continue
                if key["items"][cid]["kind"] == "variant" and f"{condition}/{cid}" not in records:
                    problems.append(f"{run_id} {condition} {cid}: not judged (scripts.final_judge)")
                if uses_f1m(config) and f"{condition}/{cid}" not in coverage:
                    problems.append(f"{run_id} {condition} {cid}: no coverage record (scripts.final_coverage)")
    return problems


# ---------- evaluator ----------

class FinalEvaluator(Evaluator):
    """Study 1's Evaluator on the final view, with the key and target-step columns."""

    def __init__(self, config: dict, run_ids: list[str], out: Path, matcher=None):
        self.key = load_key(config)
        self.judged = {r: judge_records(config, r) for r in run_ids}
        self.coverage = {r: coverage_records(config, r) for r in run_ids} if uses_f1m(config) else None
        self.source_config = config
        super().__init__(final_eval_view(config, run_ids, out), matcher)

    def runs(self, run_ids: list[str] | None = None) -> list[dict]:
        """run_info of the requested runs, with the fields Study 1's evaluator reads (provider, model, conditions)."""
        wanted = run_ids or self.config["statistics"]["runs"]
        runs = []
        for run in RunFolder.find_runs(self.config):
            if run["run_id"] in wanted:
                present = [c for c in self.conditions if (run["path"] / c).is_dir()]
                runs.append(run | {"provider": "openai", "model": run.get("generator_model"), "conditions": present})
        return runs

    def evaluate_case(self, run: dict, condition: str, case_id: str, threshold: float | None = None,
                      save_details: bool = True, case_dir: Path | None = None) -> dict:
        from scripts.final_judge import model_tasks
        row = super().evaluate_case(run, condition, case_id, threshold, save_details, case_dir)
        item = self.key["items"][case_id]
        row |= {"case_kind": item["kind"], "base": item["base"], "group": item.get("group")}
        if self.coverage is not None:
            from src.meaning_f1 import meaning_f1
            coverage = self.coverage.get(run["run_id"], {}).get(f"{condition}/{case_id}")
            if coverage is None:
                raise ValueError(f"{run['run_id']} {condition}/{case_id} has no coverage record (scripts.final_coverage)")
            judged = self.judged.get(run["run_id"], {}).get(f"{condition}/{case_id}") if item["kind"] == "variant" else None
            if item["kind"] == "variant" and judged is None:
                raise ValueError(f"{run['run_id']} {condition}/{case_id} has no judge record (scripts.final_judge)")
            row |= meaning_f1(coverage, judged)
        empty = {"target_step_present": None, "target_step_check": None, "target_step_task": None,
                 "target_step_similarity": None, "target_step_present_embedding": None}
        if item["kind"] != "variant":
            return row | empty
        record = self.judged.get(run["run_id"], {}).get(f"{condition}/{case_id}")
        if record is None:
            raise ValueError(f"{run['run_id']} {condition}/{case_id} has no judge record (scripts.final_judge)")
        case_dir = case_dir or run["path"] / condition / case_id
        try:
            tasks = model_tasks(case_dir, self.config)
        except ValueError:
            tasks = None
        similarity = max(self.matcher.best_similarity(tasks, [item["expected_step"]])) if tasks else 0.0
        limit = self.matcher.threshold if threshold is None else threshold
        return row | {"target_step_present": int(record["present"]), "target_step_check": record["check"],
                      "target_step_task": (record["answer"] or {}).get("task") if record["present"] else None,
                      "target_step_similarity": round(float(similarity), 4),
                      "target_step_present_embedding": int(similarity >= limit)}


# ---------- tables ----------

def rows_for(table: pd.DataFrame, scope: str) -> pd.DataFrame:
    return {"all": table, "variant": table[table["case_kind"] == "variant"],
            "base": table[table["case_kind"] == "base"]}[scope]


def primary_tests(table: pd.DataFrame, config: dict) -> pd.DataFrame:
    s, ev = config["statistics"], config["final_run"]["evaluation"]
    conditions = ev["conditions"]
    rows = []
    for metric, scope in primary_metrics(config):
        sub = rows_for(table, scope)
        analysis = Analysis(sub, s, conditions)
        means = case_means(sub, metric, conditions, s["round_decimals"])
        rows.append({"metric": metric, "cases": scope, "comparison": " vs ".join(conditions), "role": "friedman",
                     **friedman_test(means, conditions)})
        for pairs, role in ((ev["primary_pairs"], "planned"), (ev["secondary_pairs"], "secondary"),
                            (ev["descriptive_pairs"], "descriptive")):
            rows += [{"cases": scope} | analysis.comparison_row(means, metric, a, b, role) for a, b in pairs]
    result = pd.DataFrame(rows)
    planned = result["role"] == "planned"
    result.loc[planned, "p_holm"] = holm(result.loc[planned, "p"].tolist())
    result.loc[planned, "significant_holm"] = result.loc[planned, "p_holm"] < s["alpha"]
    return result


def secondary_metrics(config: dict) -> list[str]:
    primary = [metric for metric, _ in primary_metrics(config)]
    return (["f1"] if "f1" not in primary else []) + SECONDARY


def secondary_effects(table: pd.DataFrame, config: dict) -> pd.DataFrame:
    s, conditions = config["statistics"], config["final_run"]["evaluation"]["conditions"]
    role = config["final_run"]["evaluation"]["secondary_effects_role"]
    rows = []
    for metric in secondary_metrics(config):
        sub = rows_for(table, "variant" if metric.startswith("target_step") else "all")
        if pd.to_numeric(sub[metric], errors="coerce").isna().all():
            rows.append({"metric": metric, "note": "not computed (no values)"})
            continue
        means = case_means(sub, metric, conditions, s["round_decimals"])
        analysis = Analysis(sub, s, conditions)
        rows += [analysis.comparison_row(means, metric, a, b, role) for a, b in
                 (("C3", "C1"), ("C3", "C2"), ("C2", "C1"))]
    return pd.DataFrame(rows)


def over_application(table: pd.DataFrame, config: dict) -> pd.DataFrame:
    s, conditions = config["statistics"], config["final_run"]["evaluation"]["conditions"]
    bases = rows_for(table, "base")
    rows = []
    for metric, role in ((OVERAPPLY, "overapplication"), (OVERAPPLY_SILVER, "descriptive")):
        if pd.to_numeric(bases[metric], errors="coerce").isna().all():
            rows.append({"metric": metric, "note": "not computed (no silver)"})
            continue
        means = case_means(bases, metric, conditions, s["round_decimals"])
        rows.append({"cases": "base"} | Analysis(bases, s, conditions).comparison_row(means, metric, "C3", "C2", role))
    return pd.DataFrame(rows)


def condition_summary(table: pd.DataFrame, config: dict) -> pd.DataFrame:
    s, conditions = config["statistics"], config["final_run"]["evaluation"]["conditions"]
    rows = []
    for condition in conditions:
        group = table[table["condition"] == condition]
        variants = group[group["case_kind"] == "variant"]
        row = {"condition": condition, "n_generations": len(group),
               "n_valid": int(group["valid"].astype(bool).sum()),
               "n_valid_or_rescued": int((group["valid"].astype(bool) | group["di_stripped"].astype(bool)).sum()),
               "target_step_present": f"{int(pd.to_numeric(variants['target_step_present']).sum())}/{len(variants)}",
               "target_step_present_embedding":
                   f"{int(pd.to_numeric(variants['target_step_present_embedding']).sum())}/{len(variants)}",
               "judge_task_not_in_model": int((variants["target_step_check"] == "task not in model").sum()),
               "judge_no_usable_model": int((variants["target_step_check"] == "no usable model").sum())}
        for metric in ["f1"] + (["f1m"] if "f1m" in table else []) + ["behavioral_similarity", OVERAPPLY]:
            means = case_means(group, metric, [condition], s["round_decimals"])[condition]
            row[f"{metric}_mean_of_case_means"] = means.mean() if means.notna().any() else np.nan
        rows.append(row)
    return pd.DataFrame(rows)


def statistics_tables(table: pd.DataFrame, config: dict) -> dict[str, pd.DataFrame]:
    analysis = Analysis(table, config["statistics"], config["final_run"]["evaluation"]["conditions"])
    return {"final_condition_summary.csv": condition_summary(table, config),
            "final_primary_tests.csv": primary_tests(table, config),
            "final_secondary_effects.csv": secondary_effects(table, config),
            "final_over_application.csv": over_application(table, config),
            "final_failure_types.csv": analysis.failure_types()}


def main(argv: list[str] | None = None, config: dict | None = None, matcher=None) -> dict:
    config = config or load_config()
    parser = argparse.ArgumentParser(description="Evaluate the final run (no LLM call).")
    parser.add_argument("--smoke", help="a smoke run id: evaluation and summary only, no gate, no tests")
    args = parser.parse_args(argv)
    smoke = args.smoke
    if smoke:
        if not smoke.startswith(config["evaluation"]["smoke_run_prefix"]):
            raise SystemExit(f"--smoke takes a smoke run id (starting with {config['evaluation']['smoke_run_prefix']})")
        run_ids = [smoke]
    else:
        problems = final_gate(config)
        if problems:
            raise SystemExit("Final evaluation closed:\n  " + "\n  ".join(problems[:30])
                             + (f"\n  ... and {len(problems) - 30} more" if len(problems) > 30 else ""))
        run_ids = list(config["final_run"]["evaluation"]["runs"])
    out = output_dir(config, smoke)
    evaluator = FinalEvaluator(config, run_ids, out, matcher)
    rows = []
    for run in evaluator.runs(run_ids):
        for condition in run["conditions"]:
            for cid in evaluator.case_ids:
                if smoke and not (run["path"] / condition / cid / config["paths"]["validation_file"]).exists():
                    continue
                rows.append(evaluator.evaluate_case(run, condition, cid))
    table = pd.DataFrame(rows)
    out.mkdir(parents=True, exist_ok=True)
    table.to_csv(out / "final_evaluation.csv", index=False)
    tables = ({"final_condition_summary.csv": condition_summary(table, config)} if smoke
              else statistics_tables(table, config))
    for name, frame in tables.items():
        frame.to_csv(out / name, index=False)
    pd.set_option("display.width", 250)
    pd.set_option("display.max_columns", 30)
    print(f"Evaluated {len(table)} rows. Saved in {out}")
    for name, frame in tables.items():
        print(f"\n=== {name} ===")
        print(frame.round(4).to_string(index=False).encode("ascii", "replace").decode("ascii"))
    return {"table": table, **tables}


if __name__ == "__main__":
    main()
