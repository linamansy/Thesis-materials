"""Study 2 evaluation adapter: scores the Study 2 passes with Study 1's Evaluator, adds the retry-rule columns, and
writes everything into its own folder (config.yaml study2_eval.output_dir, never results/evaluation*.csv).

What is scored (decisions of 6 Nov 2026, see the Study 2 analysis-plan addendum):
  - passes study2_rep1..3 (study2_eval.runs), 13 cases each (study2_cases.ids)
  - main conditions C1, C2, C3, and the sensitivity condition C3b (descriptive only)
  - HEADLINE = the chosen attempt (the case folder, where src/run_study2.py copied it), valid after rescue
    (strictly valid, or rescued by Study 1's diagram rule, src/di_rescue.py); scored exactly as in Study 1
  - ATTEMPT 1 = <case>/attempts/1/, scored the same way (Evaluator.evaluate_case with case_dir); always reported
    beside the headline, never tested. When chosen_attempt = 1 both are the same files, so the values are equal.

Gate (study2_gate): evaluation REFUSES while any pass x condition x case lacks its result (validation.json,
attempts.json and attempts/1/validation.json; for C3b also c3b_source.json). A missing case is never scored 0.

Silver (study2_eval.silver_path, the Study 2 silver; the Study 1 silver is never read):
  - file missing: evaluation still runs; the silver columns are "NOT COMPUTED" (never filled from Study 1)
  - file present: it must store frozen_retrieval_sha256 = study2_run.frozen_sha256, otherwise evaluation stops

Outputs in study2_eval.output_dir (names in study2_eval.files):
  study2_evaluation.csv               one row per pass x condition x case: Study 1's columns + the Study 2 columns
  study2_condition_summary.csv        one row per condition: validity counts, attempts, attempt-1 means, C3b = C3
  study2_primary_tests.csv            Friedman + Wilcoxon C3 vs C1 / C3 vs C2 with Holm, on C1, C2, C3 ONLY
                                      (src/statistics.py Analysis.planned_tests, unchanged)
  study2_descriptive_differences.csv  median paired difference + bootstrap 95% CI (seed statistics.bootstrap_seed),
                                      NO p-value and NO verdict, for: headline, attempt 1, strict scoring (rescued files
                                      count 0); C3b minus C3; subgroups strong vs rest, development vs non-development
  study2_over_application.csv         addendum section 6: C3 vs C2 on n_extra_knowledge_traceable (main, silver-free) and,
                                      beside it, n_unjustified_knowledge_additions (provisional; NOT COMPUTED without the
                                      Study 2 silver). Study 1's method, src/statistics.py Analysis.overapplication,
                                      unchanged: median paired difference, bootstrap 95% CI, two-sided Wilcoxon, uncorrected
Per-case evaluation.json files are written next to the headline file, as in Study 1 (not for attempts/1/).

Run from the project root (after all three passes and the Study 2 silver):
  .venv\\Scripts\\python.exe -m src.evaluate_study2
"""

import copy
import json
import os
from pathlib import Path

import pandas as pd

from src.config import RESULTS_DIR_VARIABLE, RESULTS_PREFIX, load_config, project_path
from src.evaluate import Evaluator
from src.run_folder import RunFolder
from src.run_study2 import ATTEMPTS_DIR, ATTEMPTS_FILE, C3B_SOURCE_FILE, PASS_RUN_ID
from src.stage_gates import stop_if_closed
from src.statistics import Analysis, bootstrap_median_ci, case_means, holm, paired_differences

SILVER_SHA_FIELD = "frozen_retrieval_sha256"   # the frozen-retrieval SHA-256 the silver file stores
NOT_COMPUTED = "NOT COMPUTED"                   # silver columns when there is no Study 2 silver for the case
SILVER_COLUMNS = ["n_required_steps", "requirement_coverage", "n_extra_justified", "precision_adjusted",
                  "n_unjustified_knowledge_additions"]

# Attempt-1 columns: <name in the Study 2 table> -> <Study 1 column of the attempts/1/ evaluation>
ATTEMPT1_COLUMNS = {"attempt1_generation_succeeded": "generation_succeeded", "attempt1_valid": "valid",
                    "attempt1_di_stripped": "di_stripped", "attempt1_failure_type": "failure_type",
                    "attempt1_precision": "precision", "attempt1_recall": "recall", "attempt1_f1": "f1",
                    "attempt1_behavioral_similarity": "behavioral_similarity",
                    "attempt1_behavioral_computable": "behavioral_computable"}

# The primary metrics in each scoring version of the descriptive table
VERSIONS = {"headline": {"f1": "f1", "behavioral_similarity": "behavioral_similarity"},
            "attempt1": {"f1": "attempt1_f1", "behavioral_similarity": "attempt1_behavioral_similarity"},
            "strict": {"f1": "strict_f1", "behavioral_similarity": "strict_behavioral_similarity"}}


# ---------- config view ----------

def results_path(value: str) -> str:
    """output_dir is not under config paths, so it is moved like them when THESIS_RESULTS_DIR is set (tests)."""
    results_dir = os.environ.get(RESULTS_DIR_VARIABLE)
    if results_dir and value.startswith(RESULTS_PREFIX):
        return str(Path(results_dir) / value[len(RESULTS_PREFIX):])
    return value


def conditions_of(config: dict) -> list[str]:
    s2 = config["study2_eval"]
    return list(s2["main_conditions"]) + [s2["sensitivity_condition"]]


def study2_eval_view(config: dict) -> dict:
    """A copy of the config for the Study 2 evaluation; the config itself is never changed. The Study 2 passes,
    conditions and cases; the Study 2 silver; and every output path of the Evaluator moved into output_dir."""
    view = copy.deepcopy(config)
    s2 = config["study2_eval"]
    out = results_path(s2["output_dir"])
    view["conditions"] = conditions_of(config)
    view["cases"]["ids"] = list(config["study2_cases"]["ids"])
    view["statistics"]["runs"] = list(s2["runs"])
    view["paths"] |= {
        "silver_reference": s2["silver_path"],
        "evaluation": f"{out}/{s2['files']['evaluation']}",
        "evaluation_run_summary": f"{out}/evaluation_run_summary.csv",       # Study 1 methods, if ever called
        "evaluation_summary": f"{out}/evaluation_summary.csv",
        "evaluation_threshold_csv": f"{out}/sensitivity/evaluation_threshold_{{threshold}}.csv",
        "evaluation_sensitivity_summary": f"{out}/sensitivity/summary.csv",
        "evaluation_trace_csv": f"{out}/sensitivity/trace_threshold_{{threshold}}.csv",
        "evaluation_trace_summary": f"{out}/sensitivity/trace_summary.csv",
        "statistics_dir": out,
    }
    return view


# ---------- gate ----------

def silver_problems(config: dict) -> list[str]:
    """No problem if the Study 2 silver does not exist; if it exists, its stored SR SHA-256 must match."""
    path = project_path(config["study2_eval"]["silver_path"])
    if not path.exists():
        return []
    stored = json.loads(path.read_text(encoding="utf-8")).get(SILVER_SHA_FIELD)
    expected = config["study2_run"]["frozen_sha256"]
    if stored != expected:
        return [f"the Study 2 silver {path} was built on another frozen retrieval "
                f"({SILVER_SHA_FIELD} {stored} != study2_run.frozen_sha256 {expected})"]
    return []


def required_files(case_dir: Path, condition: str, config: dict) -> list[Path]:
    paths = config["paths"]
    files = [case_dir / paths["validation_file"], case_dir / ATTEMPTS_FILE,
             case_dir / ATTEMPTS_DIR / "1" / paths["validation_file"]]
    if condition == config["study2_eval"]["sensitivity_condition"]:
        files.append(case_dir / C3B_SOURCE_FILE)
    return files


def study2_gate(config: dict) -> list[str]:
    """Every problem that stops the Study 2 evaluation (empty list = open): a mismatching silver, a missing pass, a
    pass whose run_info repetition is not the number in its id, and every pass x condition x case without its files."""
    problems = silver_problems(config)
    runs = {r["run_id"]: r for r in RunFolder.find_runs(config)}
    for run_id in config["study2_eval"]["runs"]:
        if run_id not in runs:
            problems.append(f"pass {run_id} does not exist")
            continue
        match = PASS_RUN_ID.match(run_id)
        if match and runs[run_id].get("repetition") != int(match.group(1)):
            problems.append(f"pass {run_id} has repetition {runs[run_id].get('repetition')} in run_info.json")
        for condition in conditions_of(config):
            for case_id in config["study2_cases"]["ids"]:
                case_dir = runs[run_id]["path"] / condition / case_id
                missing = [p.relative_to(case_dir).as_posix() for p in required_files(case_dir, condition, config)
                           if not p.exists()]
                if missing:
                    problems.append(f"{run_id} {condition} {case_id}: missing {', '.join(missing)}")
    return problems


# ---------- evaluator ----------

class Study2Evaluator(Evaluator):
    """Study 1's Evaluator on the Study 2 config view, with the retry-rule columns and the Study 2 gate."""

    def __init__(self, config: dict, matcher=None):
        problems = silver_problems(config)   # before anything is loaded
        if problems:
            raise ValueError("; ".join(problems))
        super().__init__(study2_eval_view(config), matcher)   # loads the Study 2 silver only (if it exists)
        s2 = config["study2_eval"]
        self.main_conditions = list(s2["main_conditions"])
        self.sensitivity_condition = s2["sensitivity_condition"]
        self.strong = set(s2["subgroups"]["strong"])
        self.labels = config["study2_cases"].get("labels", {})

    def silver_columns(self, row: dict, case_id: str) -> dict:
        """NOT COMPUTED where there is no Study 2 silver for the case (never a Study 1 value)."""
        if self.silver is not None and case_id in self.silver:
            return row
        return row | {column: NOT_COMPUTED for column in SILVER_COLUMNS}

    def evaluate_study2_case(self, run: dict, condition: str, case_id: str, threshold: float | None = None,
                             save_details: bool = True) -> dict:
        """One CSV row: the headline (chosen attempt, case folder), attempt 1 (attempts/1/) and attempts.json."""
        case_dir = run["path"] / condition / case_id
        row = self.silver_columns(self.evaluate_case(run, condition, case_id, threshold, save_details), case_id)
        first = self.evaluate_case(run, condition, case_id, threshold, save_details=False,
                                   case_dir=case_dir / ATTEMPTS_DIR / "1")
        summary = json.loads((case_dir / ATTEMPTS_FILE).read_text(encoding="utf-8"))
        seconds = [a["seconds"] for a in summary["attempts"] if a.get("seconds") is not None]
        c3b_equals_c3 = None
        if condition == self.sensitivity_condition:
            c3b_equals_c3 = json.loads((case_dir / C3B_SOURCE_FILE).read_text(encoding="utf-8"))["c3b_equals_c3"]
        return row | {
            "pass": run["repetition"],
            "case_label": self.labels.get(case_id),
            "strong_case": case_id in self.strong,
            "valid_after_rescue": bool(row["valid"] or row["di_stripped"]),
            "chosen_attempt": summary["chosen_attempt"],
            "n_attempts": len(summary["attempts"]),        # generator calls made (0 if the knowledge block failed)
            "stop_reason": summary["stop_reason"],
            "max_attempts_reached": summary["stop_reason"] == "max_attempts_reached",
            "knowledge_block_failed": summary["stop_reason"] == "knowledge_block_failed",
            **{name: first[column] for name, column in ATTEMPT1_COLUMNS.items()},
            "attempt1_valid_after_rescue": bool(first["valid"] or first["di_stripped"]),
            "generator_seconds_total": round(sum(seconds), 1) if seconds else None,
            "c3b_equals_c3": c3b_equals_c3,
        }

    def evaluate(self, conditions: list[str] | None = None, run_ids: list[str] | None = None,
                 threshold: float | None = None, csv_path: Path | None = None,
                 save_details: bool = True) -> pd.DataFrame:
        """Every pass x condition x case, after the Study 2 gate (which always checks ALL passes); writes the CSV
        (default study2_eval.files.evaluation in output_dir)."""
        stop_if_closed(study2_gate(self.config), "Study 2 evaluation")
        rows = [self.evaluate_study2_case(run, condition, case_id, threshold, save_details)
                for run in self.runs(run_ids)
                for condition in conditions or self.conditions
                for case_id in self.case_ids]
        table = pd.DataFrame(rows)
        csv_path = csv_path or self.csv_path
        csv_path.parent.mkdir(parents=True, exist_ok=True)
        table.to_csv(csv_path, index=False)
        return table


# ---------- summaries and statistics ----------

def condition_summary(table: pd.DataFrame, sensitivity_condition: str) -> pd.DataFrame:
    """One row per condition, over all passes (descriptive, no tests).
    mean_attempts is the mean of n_attempts over ALL generations of the condition, so it includes the zeros of cases
    whose knowledge block failed (no generator call was made for them)."""
    rows = []
    for condition, group in table.groupby("condition", sort=False):
        behavioral = pd.to_numeric(group["attempt1_behavioral_similarity"], errors="coerce")
        rows.append({
            "condition": condition,
            "n_generations": len(group),
            "n_valid_strict": int(group["valid"].astype(bool).sum()),
            "n_valid_after_rescue": int(group["valid_after_rescue"].astype(bool).sum()),
            "attempt1_n_valid_strict": int(group["attempt1_valid"].astype(bool).sum()),
            "attempt1_n_valid_after_rescue": int(group["attempt1_valid_after_rescue"].astype(bool).sum()),
            "n_max_attempts_reached": int(group["max_attempts_reached"].astype(bool).sum()),
            "mean_attempts": round(group["n_attempts"].mean(), 4),
            "attempt1_f1_mean": round(pd.to_numeric(group["attempt1_f1"]).mean(), 4),
            "attempt1_behavioral_mean": round(behavioral.mean(), 4) if behavioral.count() else None,  # computable only
            "n_c3b_equals_c3": (int(group["c3b_equals_c3"].fillna(False).astype(bool).sum())
                                if condition == sensitivity_condition else None),
        })
    return pd.DataFrame(rows)


def with_strict_scores(table: pd.DataFrame) -> pd.DataFrame:
    """Strict scoring: a file that is not strictly valid (also a rescued one) counts 0."""
    valid = table["valid"].astype(bool)
    behavioral = pd.to_numeric(table["behavioral_similarity"], errors="coerce")
    return table.assign(strict_f1=table["f1"].where(valid, 0.0),
                        strict_behavioral_similarity=behavioral.where(valid, 0.0))


def main_table(table: pd.DataFrame, config: dict) -> pd.DataFrame:
    """Only the main conditions (C1, C2, C3): what enters Friedman and Holm."""
    return table[table["condition"].isin(config["study2_eval"]["main_conditions"])]


def primary_tests(table: pd.DataFrame, config: dict) -> pd.DataFrame:
    """Friedman + Holm-corrected Wilcoxon on the headline, C1/C2/C3 only (src/statistics.py, unchanged)."""
    main = config["study2_eval"]["main_conditions"]
    settings = config["statistics"]
    used = {c for pair in settings["planned_comparisons"] + settings["descriptive_comparisons"] for c in pair}
    if not used <= set(main):
        raise ValueError(f"statistics comparisons use {sorted(used - set(main))}, not main conditions {main}")
    rows = main_table(table, config)
    return Analysis(rows, settings, main).planned_tests(rows)


def main_and_c3b(table: pd.DataFrame, config: dict) -> pd.DataFrame:
    s2 = config["study2_eval"]
    return table[table["condition"].isin(list(s2["main_conditions"]) + [s2["sensitivity_condition"]])]


def secondary_tests(table: pd.DataFrame, config: dict) -> pd.DataFrame:
    """Addendum section 7 (row 15): two-sided Wilcoxon C3b vs C1 and C3b vs C2 on the primary metrics (case means over
    the passes, C3b minus the other condition), Holm over exactly these 4 tests as its own family. No Friedman.
    Same test and effect-size code as the primary family (Analysis.comparison_row); the primary Holm is not touched."""
    s2, settings = config["study2_eval"], config["statistics"]
    pairs = s2["secondary_comparisons"]
    conditions = list(dict.fromkeys(c for pair in pairs for c in pair))
    analysis = Analysis(table, settings, conditions)
    rows = []
    for metric in settings["primary_metrics"]:
        means = case_means(table, metric, conditions, settings["round_decimals"])
        rows += [analysis.comparison_row(means, metric, first, second, "secondary") for first, second in pairs]
    result = pd.DataFrame(rows)
    result["p_holm"] = holm(result["p"].tolist())   # not testable (p = NaN) counts as 1
    result["significant_holm"] = result["p_holm"] < settings["alpha"]
    result["family"] = s2["secondary_label"]
    return result


def write_secondary_tests(table: pd.DataFrame, config: dict, out_dir: Path) -> Path:
    """Writes the secondary family; refuses (writes nothing) if the file already exists."""
    path = out_dir / config["study2_eval"]["files"]["secondary_tests"]
    refuse_existing_file(path)
    out_dir.mkdir(parents=True, exist_ok=True)
    secondary_tests(table, config).to_csv(path, index=False)
    return path


def refuse_existing_file(path: Path) -> None:
    if path.exists():
        raise SystemExit(f"Not started: {path} already exists and is never overwritten")


def difference_row(table: pd.DataFrame, settings: dict, version: str, metric: str, column: str, first: str,
                   second: str, cases: str) -> dict:
    """Median of the case-level paired differences (first minus second, means over the passes) with its bootstrap
    95% CI. Descriptive: no p-value, no verdict."""
    decimals = settings["round_decimals"]
    d = pd.Series(dtype=float)
    if not table.empty:   # an empty subgroup gives n = 0 and no median
        d = paired_differences(case_means(table, column, [first, second], decimals), first, second, decimals)
    median, low, high = bootstrap_median_ci(d, settings["bootstrap_resamples"], settings["bootstrap_seed"])
    return {"table": version, "metric": metric, "comparison": f"{first} minus {second}", "cases": cases,
            "n": len(d), "median_difference": median, "ci95_low": low, "ci95_high": high}


def descriptive_differences(table: pd.DataFrame, config: dict) -> pd.DataFrame:
    """Headline, attempt 1 and strict for the main comparisons; C3b minus C3; the subgroups (headline)."""
    settings, s2 = config["statistics"], config["study2_eval"]
    comparisons = settings["planned_comparisons"] + settings["descriptive_comparisons"]
    table = with_strict_scores(table)
    main = main_table(table, config)
    rows = [difference_row(main, settings, version, metric, column, first, second, "all")
            for version, columns in VERSIONS.items() for metric, column in columns.items()
            for first, second in comparisons]
    first, second = s2["sensitivity_comparison"]
    pair = table[table["condition"].isin([first, second])]
    rows += [difference_row(pair, settings, "c3b_vs_c3", metric, column, first, second, "all")
             for metric, column in VERSIONS["headline"].items()]
    for name, ids in s2["subgroups"].items():
        inside = main["case_id"].isin(ids)
        for subset, label in ((main[inside], name), (main[~inside], f"not {name}")):
            rows += [difference_row(subset, settings, "subgroup", metric, column, a, b, label)
                     for metric, column in VERSIONS["headline"].items() for a, b in comparisons]
    return pd.DataFrame(rows)


def over_application(table: pd.DataFrame, config: dict) -> pd.DataFrame:
    """Addendum section 6: one row per measure, C3 vs C2 (statistics.overapplication_comparison), computed by Study 1's
    Analysis.overapplication with only the metric swapped. The silver measure is NOT COMPUTED when no case has a
    Study 2 silver value."""
    s2, settings = config["study2_eval"], config["statistics"]
    main = s2["main_conditions"]
    rows = main_table(table, config)
    first, second = settings["overapplication_comparison"]
    result = []
    for measure, metric in (("main", s2["overapplication_metric"]),
                            ("silver_provisional", s2["overapplication_silver_metric"])):
        if (rows[metric].astype(str) == NOT_COMPUTED).all():
            result.append({"measure": measure, "metric": metric, "comparison": f"{first} vs {second}",
                           "role": "overapplication", "note": f"{NOT_COMPUTED}: no Study 2 silver"})
            continue
        analysis = Analysis(rows, settings | {"overapplication_metric": metric}, main)
        result.append({"measure": measure} | analysis.overapplication().iloc[0].to_dict())
    return pd.DataFrame(result)


def write_tables(table: pd.DataFrame, config: dict, out_dir: Path) -> dict[str, pd.DataFrame]:
    """The summary and statistics tables, written to out_dir (study2_eval.files)."""
    files = config["study2_eval"]["files"]
    tables = {files["condition_summary"]: condition_summary(table, config["study2_eval"]["sensitivity_condition"]),
              files["primary_tests"]: primary_tests(table, config),
              files["descriptive_differences"]: descriptive_differences(table, config),
              files["over_application"]: over_application(table, config)}
    out_dir.mkdir(parents=True, exist_ok=True)
    for name, frame in tables.items():
        frame.to_csv(out_dir / name, index=False)
    return tables


def main() -> None:
    config = load_config()
    stop_if_closed(study2_gate(study2_eval_view(config)), "Study 2 evaluation")
    out_dir = project_path(results_path(config["study2_eval"]["output_dir"]))
    refuse_existing_file(out_dir / config["study2_eval"]["files"]["secondary_tests"])   # before any work
    evaluator = Study2Evaluator(config)
    table = evaluator.evaluate()
    tables = write_tables(table, config, out_dir)
    secondary = main_and_c3b(table, config)
    write_secondary_tests(secondary, config, out_dir)
    tables[config["study2_eval"]["files"]["secondary_tests"]] = secondary_tests(secondary, config)
    pd.set_option("display.width", 250)
    pd.set_option("display.max_columns", 30)
    print(f"Evaluated {len(table)} rows ({table['run_id'].nunique()} passes x {table['condition'].nunique()} "
          f"conditions x {table['case_id'].nunique()} cases). Saved {evaluator.csv_path}")
    if evaluator.silver is None:
        print(f"No Study 2 silver at {config['study2_eval']['silver_path']}: silver columns are {NOT_COMPUTED}.")
    for name, frame in tables.items():
        print(f"\n=== {name} ===")
        print(frame.round(4).to_string(index=False))
    print(f"\nSaved {len(tables)} tables in {out_dir}")


if __name__ == "__main__":
    main()
