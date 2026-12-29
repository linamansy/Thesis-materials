"""RQ3 with the new research questions (FIX_LOG M112/M116): does the effect of the knowledge change with process
complexity? No LLM call; reads only saved evaluation tables and judge records.

Same test as src/final_rq2_complexity.py (kept unchanged for the earlier C3-C1 / C3-C2 tables), but with the pairs of
the new RQs and the measures of docs/prereg_gemma_analysis_17dec.md section 4 ("RQ3 (descriptive)"):

  complexity per case   ref_flow_nodes and ref_cfc (statistics.complexity_measures) from final_evaluation.csv
  effect per case       mean over the runs of C2 - C1 (RQ1: raw paragraphs) and C3 - C2 (RQ2: mediation)
                        on F1 by meaning (f1m, src/meaning_f1.py) and coverage (src/evaluate_coverage.py), all cases
  test                  Spearman correlation (src.statistics.spearman), uncorrected p, descriptive

Output in final_run.evaluation.extra_analyses.output_dir of the active study (THESIS_STUDY):
  rq3_complexity.csv      one row per complexity measure x effect: n, rho, p
  rq3_case_effects.csv    one row per case: its complexity and its effects

    .venv\\Scripts\\python.exe -m src.rq3_complexity                       (final study)
    set THESIS_STUDY=gemma & .venv\\Scripts\\python.exe -m src.rq3_complexity   (Gemma study)
"""

import pandas as pd

from src.config import load_config, project_path
from src.evaluate_study2 import results_path
from src.final_rq2_complexity import output_dir
from src.statistics import case_means, difference, spearman

PAIRS = (("C2", "C1"), ("C3", "C2"))
METRICS = ("f1m", "coverage")


def load_table(config: dict) -> pd.DataFrame:
    """One row per run x condition x case: complexity, f1m and coverage (both recomputed from the saved records)."""
    from src import evaluate_coverage, meaning_f1
    final = project_path(results_path(config["final_run"]["evaluation"]["output_dir"]))
    measures = config["statistics"]["complexity_measures"]
    keys = ["run_id", "condition", "case_id"]
    table = pd.read_csv(final / "final_evaluation.csv", dtype={"case_id": str})[keys + measures]
    f1m = meaning_f1.table(config)[keys + ["f1m"]]
    coverage = evaluate_coverage.evaluate(config)[0][keys + ["coverage"]]
    return (table.merge(f1m, on=keys, how="left", validate="one_to_one")
                 .merge(coverage, on=keys, how="left", validate="one_to_one"))


def rq3(table: pd.DataFrame, config: dict) -> tuple[pd.DataFrame, pd.DataFrame]:
    s, conditions = config["statistics"], config["final_run"]["evaluation"]["conditions"]
    measures = s["complexity_measures"]
    complexity = table.groupby("case_id")[measures].first()
    effects = pd.DataFrame(index=complexity.index)
    for metric in METRICS:
        means = case_means(table, metric, conditions, s["round_decimals"])
        for first, second in PAIRS:
            effects[f"{metric}: {first}-{second}"] = difference(means, first, second, s["round_decimals"])
    rows = [{"complexity": c, "effect": e, **spearman(complexity[c], effects[e])}
            for c in measures for e in effects.columns]
    return pd.DataFrame(rows), complexity.join(effects).reset_index()


def main(config: dict | None = None) -> dict:
    config = config or load_config()
    correlations, per_case = rq3(load_table(config), config)
    out = output_dir(config)
    out.mkdir(parents=True, exist_ok=True)
    correlations.to_csv(out / "rq3_complexity.csv", index=False)
    per_case.to_csv(out / "rq3_case_effects.csv", index=False)
    print(f"Saved in {out}\n")
    print(correlations.round(4).to_string(index=False))
    return {"correlations": correlations, "per_case": per_case}


if __name__ == "__main__":
    main()
