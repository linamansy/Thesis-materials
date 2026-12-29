"""RQ2 (EXPLORATORY, docs/explore_rq2_rq3_22nov.md, FIX_LOG M64): does the effect of mediation change with process
complexity? No LLM call; reads only the evaluation tables.

  complexity per case   ref_flow_nodes and ref_cfc (statistics.complexity_measures) from final_evaluation.csv
  effect per case       mean over the runs of C3 - C1 and C3 - C2 on target_step_present (variants), f1 (all) and,
                        if they exist, base_f1 (base_process_evaluation.csv) and coverage (coverage_evaluation.csv)
  test                  Spearman correlation of each complexity measure with each effect (src.statistics.spearman),
                        uncorrected p, read as a trend only

Output in final_run.evaluation.extra_analyses.output_dir:
  rq2_complexity.csv      one row per complexity measure x effect: n, rho, p
  rq2_case_effects.csv    one row per case: its complexity and its effects

    .venv\\Scripts\\python.exe -m src.final_rq2_complexity
"""

from pathlib import Path

import pandas as pd

from src.config import load_config, project_path
from src.evaluate_study2 import results_path
from src.statistics import case_means, difference, spearman

EFFECTS = {"target_step_present": "variant", "f1": "all", "base_f1": "all", "coverage": "all"}
PAIRS = (("C3", "C1"), ("C3", "C2"))


def output_dir(config: dict) -> Path:
    return project_path(results_path(config["final_run"]["evaluation"]["extra_analyses"]["output_dir"]))


def load_tables(config: dict) -> pd.DataFrame:
    """final_evaluation.csv with base_f1 joined in from the base-process rows when they exist."""
    final = project_path(results_path(config["final_run"]["evaluation"]["output_dir"]))
    table = pd.read_csv(final / "final_evaluation.csv", dtype={"case_id": str})
    base_path = project_path(results_path(config["final_run"]["evaluation"]["base_process"]["output_dir"])) \
        / "base_process_evaluation.csv"
    if base_path.exists():
        base = pd.read_csv(base_path, dtype={"case_id": str})[["run_id", "condition", "case_id", "base_f1"]]
        table = table.merge(base, on=["run_id", "condition", "case_id"], how="left", validate="one_to_one")
    coverage_path = output_dir(config) / "coverage_evaluation.csv"
    if coverage_path.exists():
        coverage = pd.read_csv(coverage_path, dtype={"case_id": str})[["run_id", "condition", "case_id", "coverage"]]
        table = table.merge(coverage, on=["run_id", "condition", "case_id"], how="left", validate="one_to_one")
    return table


def rq2(table: pd.DataFrame, config: dict) -> tuple[pd.DataFrame, pd.DataFrame]:
    s, conditions = config["statistics"], config["final_run"]["evaluation"]["conditions"]
    measures = s["complexity_measures"]
    complexity = table.groupby("case_id")[measures].first()
    effects = pd.DataFrame(index=complexity.index)
    for metric, scope in EFFECTS.items():
        if metric not in table.columns:
            continue
        sub = table if scope == "all" else table[table["case_kind"] == scope]
        means = case_means(sub, metric, conditions, s["round_decimals"])
        for first, second in PAIRS:
            effects[f"{metric}: {first}-{second}"] = difference(means, first, second, s["round_decimals"])
    rows = [{"complexity": c, "effect": e, **spearman(complexity[c], effects[e])}
            for c in measures for e in effects.columns]
    return pd.DataFrame(rows), complexity.join(effects).reset_index()


def main(config: dict | None = None) -> dict:
    config = config or load_config()
    correlations, per_case = rq2(load_tables(config), config)
    out = output_dir(config)
    out.mkdir(parents=True, exist_ok=True)
    correlations.to_csv(out / "rq2_complexity.csv", index=False)
    per_case.to_csv(out / "rq2_case_effects.csv", index=False)
    print(f"Saved in {out}\n")
    print(correlations.round(4).to_string(index=False))
    return {"correlations": correlations, "per_case": per_case}


if __name__ == "__main__":
    main()
