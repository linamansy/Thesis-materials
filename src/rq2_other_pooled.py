"""RQ2 on the extra study and pooled with the final study (EXPLORATORY, docs/explore_rq2_rq3_22nov.md, FIX_LOG M78).

No LLM call; reads only the evaluation tables of both studies.

  complexity per case   ref_flow_nodes and ref_cfc (statistics.complexity_measures) from each study's final_evaluation.csv
  effect per case       mean over the runs of C3 - C1 and C3 - C2 on f1 and coverage (all cases of the study);
                        target_step_present and base_f1 are left out (5 variants only; no legal-task classifier run)
  test                  Spearman of each complexity measure with each effect (src.statistics.spearman), uncorrected p

  extra study alone     15 cases of results/other_areas
  pooled                final study (27) + extra study (15) = 42 cases; effects computed within each study first

Output in the extra study's extra_analyses.output_dir (results/other_areas/extra):
  rq2_complexity.csv, rq2_case_effects.csv                 extra study alone
  rq2_pooled_complexity.csv, rq2_pooled_case_effects.csv   pooled (with a study column)

    .venv\\Scripts\\python.exe -m src.rq2_other_pooled
"""

import copy

import pandas as pd

from src.config import apply_study, load_config
from src.final_rq2_complexity import PAIRS, load_tables, output_dir
from src.statistics import case_means, difference, spearman

METRICS = ("f1", "coverage")


def case_effects(table: pd.DataFrame, config: dict) -> pd.DataFrame:
    """One row per case: its complexity measures and its C3-C1 / C3-C2 effects on METRICS."""
    s, conditions = config["statistics"], config["final_run"]["evaluation"]["conditions"]
    per_case = table.groupby("case_id")[s["complexity_measures"]].first()
    for metric in METRICS:
        means = case_means(table, metric, conditions, s["round_decimals"])
        for first, second in PAIRS:
            per_case[f"{metric}: {first}-{second}"] = difference(means, first, second, s["round_decimals"])
    return per_case.reset_index()


def correlations(per_case: pd.DataFrame, config: dict) -> pd.DataFrame:
    measures = config["statistics"]["complexity_measures"]
    effects = [f"{m}: {a}-{b}" for m in METRICS for a, b in PAIRS]
    return pd.DataFrame([{"complexity": c, "effect": e, **spearman(per_case[c], per_case[e])}
                         for c in measures for e in effects])


def study_config(base: dict, study: str) -> dict:
    return apply_study(copy.deepcopy(base), study)


def main(base_config: dict | None = None) -> dict:
    base_config = base_config or load_config()        # load_config already applies THESIS_STUDY if it is set
    final_cfg, other_cfg = study_config(base_config, "final"), study_config(base_config, "other_areas")
    if final_cfg["final_run"].get("study") != "final":
        raise SystemExit("Run without THESIS_STUDY (or THESIS_STUDY=final): this script loads both studies itself.")
    other = case_effects(load_tables(other_cfg), other_cfg).assign(study="other_areas")
    final = case_effects(load_tables(final_cfg), final_cfg).assign(study="final")
    pooled = pd.concat([final, other], ignore_index=True)
    results = {"extra": (correlations(other, other_cfg), other), "pooled": (correlations(pooled, other_cfg), pooled)}

    out = output_dir(other_cfg)
    out.mkdir(parents=True, exist_ok=True)
    for name, prefix in (("extra", "rq2"), ("pooled", "rq2_pooled")):
        corr, cases = results[name]
        corr.to_csv(out / f"{prefix}_complexity.csv", index=False)
        cases.to_csv(out / f"{prefix}_case_effects.csv", index=False)
        print(f"\n{name}: {len(cases)} cases -> {out / (prefix + '_complexity.csv')}")
        print(corr.round(4).to_string(index=False))
    return results


if __name__ == "__main__":
    main()
