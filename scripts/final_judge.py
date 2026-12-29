"""Target-step judge for the final run (EVALUATION only; docs/prereg_final_analysis_20nov.md).

For every condition and every VARIANT of a run (key.json kind "variant"), it asks TargetStepJudge (gpt-oss-120b on
Groq, temperature 0) whether the generated model has a task that performs the variant's expected_step. The judge sees
only the model's task names and the expected step (never the condition, knowledge block, description or reference).

Which model is judged: the one src/evaluate.py scores (Evaluator.scored_model): the generated file if valid, else its
copy without the diagram section if that rescues it (src/di_rescue.py). A model that is neither gets present = false
with NO call ("no usable model"), like the 0 score of every other metric.

Code check on the answer: "present" counts only if the named task is one of the model's tasks (compared without case
and extra spaces). A "present" answer naming another task is recorded with present = false and
check = "task not in model" (reported, never repaired).

Output: final_run.evaluation.judge_dir/<run id>.json: settings (prompt SHA-256 after CRLF -> LF, model, temperature,
key SHA-256) and one record per "<condition>/<case>". Written after every record; a rerun skips finished records and
refuses a file made with other settings. Only the study's runs (final_run.evaluation.runs) and smoke runs.

It calls the Groq API: run it only on a "REAL RUN" instruction.
    .venv\\Scripts\\python.exe -m scripts.final_judge --runs smoke_final
    .venv\\Scripts\\python.exe -m scripts.final_judge --runs final_rep1 final_rep2 final_rep3
"""

import argparse
import json
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from src.agents.target_step_judge import TargetStepJudge
from src.bpmn_graph import BPMNGraph
from src.config import load_config, project_path
from src.di_rescue import DIRescue
from src.evaluate_study2 import results_path
from src.final_cases import load_key, lf_file_sha256
from src.logger import RunLogger

LOG_CONDITION = "JUDGE_final"
NO_MODEL = "no usable model"
NOT_IN_MODEL = "task not in model"


def normal(text: str) -> str:
    return " ".join(str(text).split()).casefold()


def judge_dir(config: dict) -> Path:
    return project_path(results_path(config["final_run"]["evaluation"]["judge_dir"]))


def settings(config: dict) -> dict:
    ev = config["final_run"]["evaluation"]
    return {"judge_prompt": ev["judge_prompt"], "judge_prompt_sha256": lf_file_sha256(project_path(ev["judge_prompt"])),
            "model": config["silver"]["model"], "provider": config["silver"]["provider"],
            "temperature": config["silver"]["temperature"], "key_sha256": config["final_run"]["key_sha256"]}


def check_run_ids(config: dict, run_ids: list[str]) -> None:
    allowed = config["final_run"]["evaluation"]["runs"]
    smoke = config["evaluation"]["smoke_run_prefix"]
    bad = [r for r in run_ids if r not in allowed and not r.startswith(smoke)]
    if bad:
        raise ValueError(f"run id(s) {bad} are neither in final_run.evaluation.runs {allowed} nor smoke runs")


def check_frozen_prompt(config: dict) -> None:
    """When the plan is frozen (judge_prompt_sha256 set), the prompt must be that file."""
    pinned = config["final_run"]["evaluation"]["judge_prompt_sha256"]
    if pinned and settings(config)["judge_prompt_sha256"] != pinned:
        raise ValueError(f"{config['final_run']['evaluation']['judge_prompt']} differs from its frozen SHA-256 {pinned}")


def model_tasks(case_dir: Path, config: dict, rescue: DIRescue | None = None) -> list[str] | None:
    """Task names of the scored model (valid file, or rescued copy), in file order without repeats; None if none."""
    paths = config["paths"]
    validation_path = case_dir / paths["validation_file"]
    if not validation_path.exists():
        raise ValueError(f"{case_dir} has no {paths['validation_file']} (case not finished)")
    validation = json.loads(validation_path.read_text(encoding="utf-8"))
    generated = case_dir / paths["generated_bpmn_file"]
    flows = config["evaluation"]["message_flows_as_order"]
    if not validation.get("generation_succeeded"):
        return None
    with tempfile.TemporaryDirectory() as work:
        path = generated if validation.get("valid") else (rescue or DIRescue()).rescue(generated, Path(work))
        if path is None or not Path(path).exists():
            return None
        labels = BPMNGraph.from_file(path, flows).task_labels().values()
    return list(dict.fromkeys(label.strip() for label in labels if label and label.strip()))


def judge_one(judge: TargetStepJudge, record_id: str, expected: str, tasks: list[str] | None,
              expected_model: str | None) -> dict:
    base = {"expected_step": expected, "tasks": tasks, "judged_at": datetime.now(timezone.utc).isoformat()}
    if tasks is None:
        return base | {"present": False, "answer": None, "check": NO_MODEL}
    out = judge.run(case_id=record_id, expected_step=expected, tasks=tasks)
    served = judge.llm.model_for_log
    if expected_model and served != expected_model:
        raise ValueError(f"the judge answered with model {served!r}, not {expected_model!r}; nothing saved")
    if out is None:
        raise ValueError(f"{record_id}: the judge gave no valid JSON after its retry; nothing saved")
    answer = out.model_dump()
    if answer["present"] and normal(answer["task"] or "") not in {normal(t) for t in tasks}:
        return base | {"present": False, "answer": answer, "check": NOT_IN_MODEL}
    return base | {"present": bool(answer["present"]), "answer": answer, "check": "ok"}


def judge_run(config: dict, run_id: str, judge: TargetStepJudge, expected_model: str | None) -> dict:
    key = load_key(config)
    run_dir = project_path(config["final_run"]["runs_dir"]) / run_id
    if not run_dir.is_dir():
        raise ValueError(f"run {run_id} does not exist in {run_dir.parent}")
    out_path = judge_dir(config) / f"{run_id}.json"
    data = (json.loads(out_path.read_text(encoding="utf-8")) if out_path.exists()
            else {"run_id": run_id, "settings": settings(config), "records": {}})
    if data["settings"] != settings(config):
        raise ValueError(f"{out_path} was made with other settings; it is never mixed or overwritten")
    smoke = run_id.startswith(config["evaluation"]["smoke_run_prefix"])
    for condition in config["final_run"]["evaluation"]["conditions"]:
        for cid in key["case_ids"]:
            item = key["items"][cid]
            record_id = f"{condition}/{cid}"
            case_dir = run_dir / condition / cid
            if item["kind"] != "variant" or record_id in data["records"]:
                continue
            if smoke and not (case_dir / config["paths"]["validation_file"]).exists():
                continue                                    # a smoke run has only some cases
            record = judge_one(judge, record_id, item["expected_step"], model_tasks(case_dir, config), expected_model)
            data["records"][record_id] = record
            out_path.parent.mkdir(parents=True, exist_ok=True)
            tmp = out_path.with_suffix(".tmp")
            tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            tmp.replace(out_path)
            answer = record["answer"] or {}
            print(f"  {run_id} {record_id:<8} present={record['present']!s:<5} {record['check']:<17} "
                  f"{answer.get('task') or ''}".encode("ascii", "replace").decode("ascii"))
    return data


def main(argv: list[str] | None = None, llm=None, config: dict | None = None) -> dict:
    config = config or load_config()
    parser = argparse.ArgumentParser(description="Target-step judge (Groq; REAL RUN only).")
    parser.add_argument("--runs", nargs="+", required=True)
    args = parser.parse_args(argv)
    try:
        check_run_ids(config, args.runs)
        check_frozen_prompt(config)
        load_key(config)
    except ValueError as e:
        raise SystemExit(f"Not started: {e}")
    if llm is None:
        from src.llm.groq_llm import GroqLLM
        llm = GroqLLM.from_config(config)                 # GROQ_API_KEY from .env, never printed
    expected_model = None if config["model"]["provider"] == "mock" else config["silver"]["model"]   # as the silver
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")      # a new log file for every start
    logger = RunLogger(project_path(config["paths"]["logs"]), LOG_CONDITION, f"judge_{stamp}")
    judge = TargetStepJudge(llm, logger, template_path=project_path(config["final_run"]["evaluation"]["judge_prompt"]))
    results = {}
    for run_id in args.runs:
        try:
            results[run_id] = judge_run(config, run_id, judge, expected_model)
        except ValueError as e:
            raise SystemExit(f"Stopped: {e}")
        print(f"Saved {judge_dir(config) / (run_id + '.json')}")
    return results


if __name__ == "__main__":
    main()
