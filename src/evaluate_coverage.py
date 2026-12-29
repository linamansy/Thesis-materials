"""Exploratory coverage score: how much of the reference process each condition contains, added steps ignored
(docs/explore_rq2_rq3_22nov.md, FIX_LOG M64). No LLM call; reads scripts/final_coverage.py's records.

  coverage = reference steps the judge found a task for / reference steps (of the case's BASE reference model)
  A model that is neither valid nor rescued covers 0 (no judge call was made for it).

Output in final_run.evaluation.extra_analyses.output_dir:
  coverage_evaluation.csv   one row per run x condition x case (with the missed reference steps)
  coverage_summary.csv      per condition: mean of case means (all 27, bases, variants)
  coverage_effects.csv      C3 vs C1, C3 vs C2, C2 vs C1: median paired difference, bootstrap 95% CI, rank-biserial,
                            UNCORRECTED Wilcoxon p (exploratory)
  coverage_check_sample.md  20 judge decisions for Lina (seed: statistics.bootstrap_seed)

    .venv\\Scripts\\python.exe -m src.evaluate_coverage
"""

import json
import random

import pandas as pd

from scripts.final_coverage import coverage_dir
from src.config import load_config
from src.final_cases import load_key
from src.final_rq2_complexity import output_dir
from src.statistics import Analysis, case_means

PAIRS = (("C3", "C1"), ("C3", "C2"), ("C2", "C1"))


def evaluate(config: dict) -> tuple[pd.DataFrame, list[dict]]:
    key = load_key(config)
    rows, decisions = [], []
    for run_id in config["final_run"]["evaluation"]["runs"]:
        path = coverage_dir(config) / f"{run_id}.json"
        if not path.exists():
            raise ValueError(f"{path} is missing: run scripts.final_coverage --runs {run_id} first (REAL RUN)")
        records = json.loads(path.read_text(encoding="utf-8"))["records"]
        for condition in config["final_run"]["evaluation"]["conditions"]:
            for cid in key["case_ids"]:
                record = records.get(f"{condition}/{cid}")
                if record is None:
                    raise ValueError(f"{run_id} {condition}/{cid} has no coverage record")
                steps, covering = record["reference_steps"], record["covering_task"]
                covered = sum(t is not None for t in covering)
                reasons = {e["step"]: e["reason"] for e in ((record["answer"] or {}).get("steps") or [])}
                if record["check"] == "ok":
                    for n, (step, task) in enumerate(zip(steps, covering), start=1):
                        decisions.append({"run_id": run_id, "condition": condition, "case_id": cid, "step": step,
                                          "task": task, "reason": reasons.get(n, ""), "tasks": record["tasks"]})
                rows.append({"run_id": run_id, "condition": condition, "case_id": cid,
                             "case_kind": key["items"][cid]["kind"], "coverage_check": record["check"],
                             "n_reference_steps": len(steps), "n_covered": covered,
                             "coverage": round(covered / len(steps), 4) if steps else None,
                             "n_bad_numbers": len(record["bad_numbers"]), "n_unanswered": len(record["unanswered"]),
                             "missed_steps": " | ".join(s for s, t in zip(steps, covering) if t is None)})
    return pd.DataFrame(rows), decisions


def scopes(table: pd.DataFrame) -> list[tuple[str, pd.DataFrame]]:
    return [("all", table), ("base", table[table["case_kind"] == "base"]),
            ("variant", table[table["case_kind"] == "variant"])]


def summary(table: pd.DataFrame, config: dict) -> pd.DataFrame:
    s, conditions = config["statistics"], config["final_run"]["evaluation"]["conditions"]
    rows = []
    for scope, sub in scopes(table):
        for condition in conditions:
            means = case_means(sub, "coverage", [condition], s["round_decimals"])[condition]
            group = sub[sub["condition"] == condition]
            rows.append({"cases": scope, "condition": condition, "n_cases": int(sub["case_id"].nunique()),
                         "coverage": round(means.mean(), 4),
                         "n_full_coverage": int((group["coverage"] == 1.0).sum()), "n_models": len(group)})
    return pd.DataFrame(rows)


def effects(table: pd.DataFrame, config: dict) -> pd.DataFrame:
    s, conditions = config["statistics"], config["final_run"]["evaluation"]["conditions"]
    rows = []
    for scope, sub in scopes(table):
        analysis = Analysis(sub, s, conditions)
        means = case_means(sub, "coverage", conditions, s["round_decimals"])
        rows += [{"cases": scope} | analysis.comparison_row(means, "coverage", a, b, "exploratory") for a, b in PAIRS]
    return pd.DataFrame(rows)


def check_sheet(decisions: list[dict], size: int, seed: int) -> str:
    """A fixed random sample of step decisions; the condition is hidden at the bottom."""
    sample = random.Random(seed).sample(decisions, min(size, len(decisions)))
    lines = ["# Reference coverage judge: check sheet", "",
             "For each item: does the named task perform the reference step (same action, same purpose, maybe in",
             "other words)? If the judge says NOT COVERED: is there really no task that performs it? Delete the word",
             "that does not apply on the `Lina:` line. The condition is in the grey line at the bottom.", ""]
    for n, d in enumerate(sample, start=1):
        verdict = f"covered by **{d['task']}**" if d["task"] else "**NOT COVERED**"
        lines += [f"## {n}. Reference step: {d['step']}", "", f"Judge: {verdict}" +
                  (f" ({d['reason']})" if d["reason"] else ""), "",
                  "Tasks of the model: " + "; ".join(d["tasks"]), "", "Lina: right / wrong", "",
                  f"<sub>{d['run_id']} {d['condition']}/{d['case_id']}</sub>", ""]
    return "\n".join(lines)


def main(config: dict | None = None) -> dict:
    config = config or load_config()
    try:
        table, decisions = evaluate(config)
    except ValueError as e:
        raise SystemExit(f"Not evaluated: {e}")
    out = output_dir(config)
    out.mkdir(parents=True, exist_ok=True)
    tables = {"coverage_evaluation.csv": table, "coverage_summary.csv": summary(table, config),
              "coverage_effects.csv": effects(table, config)}
    for name, frame in tables.items():
        frame.to_csv(out / name, index=False)
    ex = config["final_run"]["evaluation"]["extra_analyses"]
    (out / "coverage_check_sample.md").write_text(
        check_sheet(decisions, ex["check_sample_size"], config["statistics"]["bootstrap_seed"]), encoding="utf-8")
    print(f"Evaluated {len(table)} rows. Saved in {out}")
    for name in ("coverage_summary.csv", "coverage_effects.csv"):
        print(f"\n=== {name} ===")
        print(tables[name].round(4).to_string(index=False))
    return {"table": table, "decisions": decisions, **tables}


if __name__ == "__main__":
    main()
