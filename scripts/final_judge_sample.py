"""Judge check after the full run (docs/prereg_final_analysis_20nov.md section 4, step 4). No model call.

Draws 20 judge records at random (seed 42) from every record of the study's runs (final_run.evaluation.runs) whose
model was judged by the LLM (check "ok" or "task not in model"; "no usable model" records have no answer to check),
sorted as "<run id>/<condition>/<case>" before drawing. Writes a sheet for Lina: expected step, task list, the judge's
verdict, task and reason, and an empty "Lina: right / wrong" line. Hidden from the sheet: nothing is needed to judge
except the task list and the expected step; the condition is shown only in the record id at the end of each item.

    .venv\\Scripts\\python.exe -m scripts.final_judge_sample
"""

import json
import random

from scripts.final_judge import NO_MODEL, judge_dir
from src.config import load_config

SAMPLE_SIZE = 20     # default; final_run.evaluation.judge_check_size overrides it (extra study: 10, M76)
SEED = 42


def sample(config: dict) -> list[tuple[str, dict]]:
    records = {}
    for run_id in config["final_run"]["evaluation"]["runs"]:
        path = judge_dir(config) / f"{run_id}.json"
        if not path.exists():
            raise SystemExit(f"{path} does not exist: judge every run first")
        for rid, record in json.loads(path.read_text(encoding="utf-8"))["records"].items():
            if record["check"] != NO_MODEL:
                records[f"{run_id}/{rid}"] = record
    keys = sorted(records)
    size = config["final_run"]["evaluation"].get("judge_check_size", SAMPLE_SIZE)
    chosen = random.Random(SEED).sample(keys, min(size, len(keys)))
    return [(k, records[k]) for k in chosen]


def sheet(items: list[tuple[str, dict]]) -> str:
    lines = [f"# Judge check: {len(items)} random answers (seed 42)", "",
             "For each item: does the judge's verdict fit the task list? Write right or wrong.", ""]
    for n, (rid, r) in enumerate(items, start=1):
        a = r["answer"] or {}
        lines += [f"## {n}", "", f"Expected step: {r['expected_step']}", "", "Tasks:"]
        lines += [f"- {t}" for t in r["tasks"]]
        lines += ["", f"Judge: **{'present' if a.get('present') else 'not present'}**"
                  + (f" ({a.get('task')})" if a.get("task") else "") + f" - {a.get('reason', '')}",
                  f"Code check: {r['check']}", "", "Lina: right / wrong", "", f"<sub>{rid}</sub>", ""]
    return "\n".join(lines)


def main(config: dict | None = None) -> list:
    config = config or load_config()
    items = sample(config)
    out = judge_dir(config) / "judge_check_sample.md"
    if out.exists():
        raise SystemExit(f"{out} already exists; it is never overwritten")
    out.write_text(sheet(items) + "\n", encoding="utf-8")
    print(f"{len(items)} records sampled. Saved {out}")
    return items


if __name__ == "__main__":
    main()
