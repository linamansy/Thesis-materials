"""RQ3 (EXPLORATORY, docs/explore_rq2_rq3_22nov.md, FIX_LOG M64): does C3's applicability label on the final run
agree with the silver label? No LLM call.

Every (case, paragraph) that C3's mediation labelled in the study's runs (results/runs/<run>/C3/mediation/<case>.json,
"results" list) is compared with the final silver (final_run.silver_path; gpt-oss-120b; provisional, never gold):
    C3 "applies" = silver "applicable", "may apply" = "indeterminate", "does not apply" = "not_applicable".
Kinds of pair: "target" (a variant's own paragraph, key.json accepted_target_ids), "variant other", "base".
Reported per run and over all runs, for all pairs and per kind: pairs, accuracy, Cohen's kappa
(src.rq3_agreement.cohen_kappa, as Study 1); the confusion matrix over all runs (rows silver, columns C3); and every
pair with both labels. This is AGREEMENT WITH A STRONGER MODEL, not correctness.

Output in final_run.evaluation.extra_analyses.output_dir: rq3_agreement.csv, rq3_confusion.csv, rq3_pairs.csv

    .venv\\Scripts\\python.exe -m src.final_rq3_agreement
"""

import json

import pandas as pd

from src.config import load_config, project_path
from src.final_cases import load_key
from src.final_rq2_complexity import output_dir
from src.rq3_agreement import cohen_kappa

C3_TO_SILVER = {"applies": "applicable", "may apply": "indeterminate", "does not apply": "not_applicable"}
LABELS = ["applicable", "indeterminate", "not_applicable"]


def pairs_table(config: dict) -> pd.DataFrame:
    key = load_key(config)
    silver_cases = json.loads(project_path(config["final_run"]["silver_path"]).read_text(encoding="utf-8"))["cases"]
    runs_dir = project_path(config["final_run"]["runs_dir"])
    rows = []
    for run_id in config["final_run"]["evaluation"]["runs"]:
        for cid in key["case_ids"]:
            path = runs_dir / run_id / "C3" / "mediation" / f"{cid}.json"
            if not path.exists():
                raise ValueError(f"{path} is missing (C3 mediation of a study run)")
            item = key["items"][cid]
            silver = {p["passage_id"]: p["label"] for p in (silver_cases.get(cid) or {}).get("passages", [])}
            targets = set(item.get("accepted_target_ids") or [])
            for result in json.loads(path.read_text(encoding="utf-8"))["results"]:
                pid = result["passage_id"]
                if pid not in silver:
                    raise ValueError(f"{run_id} {cid}: {pid} has no silver label")
                kind = "base" if item["kind"] == "base" else ("target" if pid in targets else "variant other")
                rows.append({"run_id": run_id, "case_id": cid, "passage_id": pid, "kind": kind,
                             "c3_label": result["label"], "c3_as_silver": C3_TO_SILVER.get(result["label"]),
                             "silver_label": silver[pid]})
    table = pd.DataFrame(rows)
    table["agree"] = table["c3_as_silver"] == table["silver_label"]
    return table


def agreement(table: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for run_id in sorted(table["run_id"].unique()) + ["all runs"]:
        sub_run = table if run_id == "all runs" else table[table["run_id"] == run_id]
        for kind in ["all", "target", "variant other", "base"]:
            sub = sub_run if kind == "all" else sub_run[sub_run["kind"] == kind]
            usable = sub[sub["c3_as_silver"].isin(LABELS) & sub["silver_label"].isin(LABELS)]
            pairs = list(zip(usable["silver_label"], usable["c3_as_silver"]))
            kappa = cohen_kappa(pairs)
            rows.append({"run_id": run_id, "pairs": kind, "n": len(usable), "n_skipped": len(sub) - len(usable),
                         "accuracy": round(usable["agree"].mean(), 4) if len(usable) else None,
                         "kappa": round(kappa, 4) if kappa is not None else None,
                         "c3_applies": int((usable["c3_as_silver"] == "applicable").sum()),
                         "silver_applicable": int((usable["silver_label"] == "applicable").sum())})
    return pd.DataFrame(rows)


def confusion(table: pd.DataFrame) -> pd.DataFrame:
    """Over all runs: rows = silver label, columns = C3 label (as silver names)."""
    return pd.crosstab(table["silver_label"], table["c3_as_silver"]).reindex(index=LABELS, columns=LABELS,
                                                                              fill_value=0)


def main(config: dict | None = None) -> dict:
    config = config or load_config()
    try:
        table = pairs_table(config)
    except ValueError as e:
        raise SystemExit(f"Not computed: {e}")
    result = agreement(table)
    matrix = confusion(table)
    out = output_dir(config)
    out.mkdir(parents=True, exist_ok=True)
    result.to_csv(out / "rq3_agreement.csv", index=False)
    matrix.to_csv(out / "rq3_confusion.csv")
    table.to_csv(out / "rq3_pairs.csv", index=False)
    print(f"Saved in {out}\n")
    print(result.to_string(index=False))
    print("\nConfusion over all runs (rows silver, columns C3):")
    print(matrix.to_string())
    return {"pairs": table, "agreement": result, "confusion": matrix}


if __name__ == "__main__":
    main()
