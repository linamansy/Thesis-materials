"""Reference-coverage judge on the final runs (EVALUATION only; EXPLORATORY, docs/explore_rq2_rq3_22nov.md).

For every condition and every case (bases and variants) of a run, ReferenceCoverageJudge (gpt-oss-120b on Groq,
temperature 0) says, for every step of the case's BASE reference model, which task of the generated model performs it.
It sees only the numbered reference steps and the numbered task names.

Which model: the one the main evaluation scores (scripts.final_judge.model_tasks). A model that is neither valid nor
rescued gets no call ("no usable model") and covers nothing.

Code check: a task number outside 1..n, or a reference step not answered, counts as not covered and is listed in
"bad_numbers" / "unanswered". If a step is answered twice, the first answer counts.

Output: final_run.evaluation.extra_analyses.coverage_dir/<run id>.json: settings and one record per
"<condition>/<case>". Written after every record; a rerun skips finished records and refuses a file made with other
settings. Only the study's runs (final_run.evaluation.runs) and smoke runs.

--groq-folder (FIX_LOG M109): write into extra_analyses.coverage_groq_dir instead, the second, full Groq check of the
coverage decisions made by Claude (coverage_dir); scripts.final_coverage_claude then reports the agreement.

It calls the Groq API: run it only on a "REAL RUN" instruction.
    .venv\\Scripts\\python.exe -m scripts.final_coverage --runs final_rep1 final_rep2 final_rep3
    .venv\\Scripts\\python.exe -m scripts.final_coverage --groq-folder --runs final_rep1 final_rep2 final_rep3
"""

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

from scripts.final_judge import NO_MODEL, check_run_ids, model_tasks
from scripts.final_legal_tasks import replace_with_retry
from src.agents.reference_coverage_judge import ReferenceCoverageJudge
from src.bpmn_graph import BPMNGraph
from src.config import load_config, project_path
from src.evaluate_study2 import results_path
from src.final_cases import lf_file_sha256, load_key
from src.logger import RunLogger

LOG_CONDITION = "COVERAGE_final"


def coverage_dir(config: dict, groq_folder: bool = False) -> Path:
    key = "coverage_groq_dir" if groq_folder else "coverage_dir"
    return project_path(results_path(config["final_run"]["evaluation"]["extra_analyses"][key]))


def settings(config: dict) -> dict:
    prompt = config["final_run"]["evaluation"]["extra_analyses"]["coverage_prompt"]
    return {"coverage_prompt": prompt, "coverage_prompt_sha256": lf_file_sha256(project_path(prompt)),
            "model": config["silver"]["model"], "provider": config["silver"]["provider"],
            "temperature": config["silver"]["temperature"], "key_sha256": config["final_run"]["key_sha256"]}


def reference_steps(config: dict, base: str) -> list[str]:
    """The task names of the base reference model, in file order, without repeats."""
    path = project_path(config["final_run"]["cases_dir"]) / base / config["paths"]["case_reference_file"]
    labels = BPMNGraph.from_file(path, config["evaluation"]["message_flows_as_order"]).task_labels().values()
    return list(dict.fromkeys(label.strip() for label in labels if label and label.strip()))


def judge_one(judge: ReferenceCoverageJudge, record_id: str, steps: list[str], tasks: list[str] | None,
              expected_model: str | None) -> dict:
    base = {"reference_steps": steps, "tasks": tasks, "judged_at": datetime.now(timezone.utc).isoformat()}
    empty = {"covering_task": [None] * len(steps), "bad_numbers": [], "unanswered": []}
    if tasks is None:
        return base | empty | {"answer": None, "check": NO_MODEL}
    if not tasks:
        return base | empty | {"answer": None, "check": "no tasks"}
    out = judge.run(case_id=record_id, steps=steps, tasks=tasks)
    served = judge.llm.model_for_log
    if expected_model and served != expected_model:
        raise ValueError(f"the coverage judge answered with model {served!r}, not {expected_model!r}; nothing saved")
    if out is None:
        raise ValueError(f"{record_id}: the coverage judge gave no valid JSON after its retry; nothing saved")
    answer = out.model_dump()
    covering, bad, seen = [None] * len(steps), [], set()
    for entry in answer["steps"]:
        n, task = entry["step"], entry["task"]
        if not 1 <= n <= len(steps) or n in seen:
            continue
        seen.add(n)
        if task is None:
            continue
        if 1 <= task <= len(tasks):
            covering[n - 1] = tasks[task - 1]
        else:
            bad.append(task)
    unanswered = [n for n in range(1, len(steps) + 1) if n not in seen]
    return base | {"covering_task": covering, "bad_numbers": bad, "unanswered": unanswered, "answer": answer,
                   "check": "ok"}


def judge_run(config: dict, run_id: str, judge: ReferenceCoverageJudge, expected_model: str | None,
              groq_folder: bool = False) -> dict:
    key = load_key(config)
    run_dir = project_path(config["final_run"]["runs_dir"]) / run_id
    if not run_dir.is_dir():
        raise ValueError(f"run {run_id} does not exist in {run_dir.parent}")
    out_path = coverage_dir(config, groq_folder) / f"{run_id}.json"
    data = (json.loads(out_path.read_text(encoding="utf-8")) if out_path.exists()
            else {"run_id": run_id, "settings": settings(config), "records": {}})
    if data["settings"] != settings(config):
        raise ValueError(f"{out_path} was made with other settings; it is never mixed or overwritten")
    smoke = run_id.startswith(config["evaluation"]["smoke_run_prefix"])
    for condition in config["final_run"]["evaluation"]["conditions"]:
        for cid in key["case_ids"]:
            record_id = f"{condition}/{cid}"
            case_dir = run_dir / condition / cid
            if record_id in data["records"]:
                continue
            if smoke and not (case_dir / config["paths"]["validation_file"]).exists():
                continue                                    # a smoke run has only some cases
            steps = reference_steps(config, key["items"][cid]["base"])
            record = judge_one(judge, record_id, steps, model_tasks(case_dir, config), expected_model)
            data["records"][record_id] = record
            out_path.parent.mkdir(parents=True, exist_ok=True)
            tmp = out_path.with_suffix(".tmp")
            tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            replace_with_retry(tmp, out_path)
            covered = sum(t is not None for t in record["covering_task"])
            print(f"  {run_id} {record_id:<8} {record['check']:<16} covered {covered} of {len(steps)}", flush=True)
    return data


def main(argv: list[str] | None = None, llm=None, config: dict | None = None) -> dict:
    config = config or load_config()
    parser = argparse.ArgumentParser(description="Reference-coverage judge (Groq; REAL RUN only).")
    parser.add_argument("--runs", nargs="+", required=True)
    parser.add_argument("--groq-folder", action="store_true",
                        help="write into extra_analyses.coverage_groq_dir (second check of Claude's decisions)")
    args = parser.parse_args(argv)
    try:
        check_run_ids(config, args.runs)
        load_key(config)
        if coverage_dir(config, args.groq_folder) == coverage_dir(config, not args.groq_folder):
            raise ValueError("coverage_dir and coverage_groq_dir are the same folder")
    except ValueError as e:
        raise SystemExit(f"Not started: {e}")
    if llm is None:
        from src.llm.groq_llm import GroqLLM
        llm = GroqLLM.from_config(config)                 # GROQ_API_KEY from .env, never printed
    expected_model = None if config["model"]["provider"] == "mock" else config["silver"]["model"]
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")      # a new log file for every start
    logger = RunLogger(project_path(config["paths"]["logs"]), LOG_CONDITION, f"coverage_{stamp}")
    judge = ReferenceCoverageJudge(llm, logger, template_path=project_path(
        config["final_run"]["evaluation"]["extra_analyses"]["coverage_prompt"]))
    results = {}
    for run_id in args.runs:
        try:
            results[run_id] = judge_run(config, run_id, judge, expected_model, args.groq_folder)
        except ValueError as e:
            raise SystemExit(f"Stopped: {e}")
        print(f"Saved {coverage_dir(config, args.groq_folder) / (run_id + '.json')}")
    return results


if __name__ == "__main__":
    main()
