"""Legal-task classifier on the final runs (EVALUATION only; EXPLORATORY, docs/explore_base_process_22nov.md).

For every condition and every case (bases and variants) of a run, it asks LegalTaskClassifier (gpt-oss-120b on Groq,
temperature 0) which tasks of the generated model are legal steps. The classifier sees only the numbered task names.

Which model: the one the main evaluation scores (scripts.final_judge.model_tasks: the valid file, or its copy without
the diagram section if that rescues it). A model that is neither gets no call ("no usable model").

Code check on the answer: a number outside 1..n is ignored and counted in "ignored_numbers"; a number listed twice
counts once. Tasks not listed are normal.

Output: final_run.evaluation.base_process.classifier_dir/<run id>.json: settings (prompt SHA-256 after CRLF -> LF,
model, temperature) and one record per "<condition>/<case>". Written after every record; a rerun skips finished records
and refuses a file made with other settings. Only the study's runs (final_run.evaluation.runs) and smoke runs.

It calls the Groq API: run it only on a "REAL RUN" instruction.
    .venv\\Scripts\\python.exe -m scripts.final_legal_tasks --runs final_rep1 final_rep2 final_rep3
"""

import argparse
import json
import time
from datetime import datetime, timezone
from pathlib import Path

from scripts.final_judge import NO_MODEL, check_run_ids, model_tasks
from src.agents.legal_task_classifier import LegalTaskClassifier
from src.config import load_config, project_path
from src.evaluate_study2 import results_path
from src.final_cases import lf_file_sha256, load_key
from src.logger import RunLogger

LOG_CONDITION = "LEGALTASKS_final"


def classifier_dir(config: dict) -> Path:
    return project_path(results_path(config["final_run"]["evaluation"]["base_process"]["classifier_dir"]))


def settings(config: dict) -> dict:
    prompt = config["final_run"]["evaluation"]["base_process"]["classifier_prompt"]
    return {"classifier_prompt": prompt, "classifier_prompt_sha256": lf_file_sha256(project_path(prompt)),
            "model": config["silver"]["model"], "provider": config["silver"]["provider"],
            "temperature": config["silver"]["temperature"]}


def replace_with_retry(tmp: Path, target: Path, tries: int = 10, wait: float = 0.5) -> None:
    """tmp -> target. Windows can hold a short lock on the target (antivirus, indexing): wait and try again."""
    for attempt in range(tries):
        try:
            tmp.replace(target)
            return
        except PermissionError:
            if attempt == tries - 1:
                raise
            time.sleep(wait)


def classify_one(classifier: LegalTaskClassifier, record_id: str, tasks: list[str] | None,
                 expected_model: str | None) -> dict:
    base = {"tasks": tasks, "classified_at": datetime.now(timezone.utc).isoformat()}
    if tasks is None:
        return base | {"legal_tasks": [], "answer": None, "ignored_numbers": [], "check": NO_MODEL}
    if not tasks:
        return base | {"legal_tasks": [], "answer": None, "ignored_numbers": [], "check": "no tasks"}
    out = classifier.run(case_id=record_id, tasks=tasks)
    served = classifier.llm.model_for_log
    if expected_model and served != expected_model:
        raise ValueError(f"the classifier answered with model {served!r}, not {expected_model!r}; nothing saved")
    if out is None:
        raise ValueError(f"{record_id}: the classifier gave no valid JSON after its retry; nothing saved")
    answer = out.model_dump()
    numbers = [step["number"] for step in answer["legal_steps"]]
    ignored = [n for n in numbers if not 1 <= n <= len(tasks)]
    legal = [tasks[n - 1] for n in dict.fromkeys(numbers) if 1 <= n <= len(tasks)]
    return base | {"legal_tasks": legal, "answer": answer, "ignored_numbers": ignored, "check": "ok"}


def classify_run(config: dict, run_id: str, classifier: LegalTaskClassifier, expected_model: str | None) -> dict:
    key = load_key(config)
    run_dir = project_path(config["final_run"]["runs_dir"]) / run_id
    if not run_dir.is_dir():
        raise ValueError(f"run {run_id} does not exist in {run_dir.parent}")
    out_path = classifier_dir(config) / f"{run_id}.json"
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
            record = classify_one(classifier, record_id, model_tasks(case_dir, config), expected_model)
            data["records"][record_id] = record
            out_path.parent.mkdir(parents=True, exist_ok=True)
            tmp = out_path.with_suffix(".tmp")
            tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            replace_with_retry(tmp, out_path)
            print(f"  {run_id} {record_id:<8} {record['check']:<16} legal={len(record['legal_tasks'])} "
                  f"of {len(record['tasks'] or [])}")
    return data


def main(argv: list[str] | None = None, llm=None, config: dict | None = None) -> dict:
    config = config or load_config()
    parser = argparse.ArgumentParser(description="Legal-task classifier (Groq; REAL RUN only).")
    parser.add_argument("--runs", nargs="+", required=True)
    args = parser.parse_args(argv)
    try:
        check_run_ids(config, args.runs)
        load_key(config)
    except ValueError as e:
        raise SystemExit(f"Not started: {e}")
    if llm is None:
        from src.llm.groq_llm import GroqLLM
        llm = GroqLLM.from_config(config)                 # GROQ_API_KEY from .env, never printed
    expected_model = None if config["model"]["provider"] == "mock" else config["silver"]["model"]
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")      # a new log file for every start
    logger = RunLogger(project_path(config["paths"]["logs"]), LOG_CONDITION, f"legal_{stamp}")
    classifier = LegalTaskClassifier(llm, logger, template_path=project_path(
        config["final_run"]["evaluation"]["base_process"]["classifier_prompt"]))
    results = {}
    for run_id in args.runs:
        try:
            results[run_id] = classify_run(config, run_id, classifier, expected_model)
        except ValueError as e:
            raise SystemExit(f"Stopped: {e}")
        print(f"Saved {classifier_dir(config) / (run_id + '.json')}")
    return results


if __name__ == "__main__":
    main()
