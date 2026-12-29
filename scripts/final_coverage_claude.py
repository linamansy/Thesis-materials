"""Reference coverage judged by Claude (EVALUATION only; EXPLORATORY, docs/explore_rq2_rq3_22nov.md, FIX_LOG M65).

Why: the Groq coverage judge (scripts/final_coverage.py) was limited by Groq's free daily token limit to about one
call every 7-8 minutes (about 22 hours for the 243 diagrams). Lina stopped it after 63 records (22 Nov 2026) and asked
Claude (claude-opus-5-5, in the Claude Code session) to make the same decisions itself.

Claude saw exactly what the Groq judge sees: the numbered steps of the case's BASE reference model and the numbered
task names of the scored model (scripts.final_judge.model_tasks), and followed the same rule
(prompts/reference_coverage_judge.txt): a step is covered by the task that performs it (same action and purpose, also
in other words or as part of a broader task; one task may cover several steps). The conditions were visible to Claude
(not blinded); this is a stated limitation.

The decisions are in final_run.evaluation.extra_analyses.coverage_answers, one line per diagram:
    <repetition>|<condition>|<case>: <task covering R1>,<task covering R2>,...   (0 = not covered; NONE = no usable model)

This script (no LLM call) checks every line against the reference steps and the model's tasks, writes the records in
the same format as scripts/final_coverage.py (coverage_dir/<run id>.json, read by src.evaluate_coverage), and compares
Claude's decisions with the 63 finished Groq records (coverage_groq_dir): step agreement and Cohen's kappa.

    .venv\\Scripts\\python.exe -m scripts.final_coverage_claude
"""

import json
from datetime import datetime, timezone
from pathlib import Path

from scripts.final_coverage import coverage_dir, reference_steps
from scripts.final_judge import NO_MODEL, model_tasks
from src.config import load_config, project_path
from src.evaluate_study2 import results_path
from src.final_cases import lf_file_sha256, load_key
from src.rq3_agreement import cohen_kappa

JUDGE = "claude-opus-5-5 (Claude Code session, decisions written by hand)"


def answers_path(config: dict) -> Path:
    return project_path(results_path(config["final_run"]["evaluation"]["extra_analyses"]["coverage_answers"]))


def read_answers(path: Path) -> dict[str, list[int] | None]:
    """'1|C1|01: 8,4,0' -> {'1|C1|01': [8, 4, 0]}; 'NONE' -> None."""
    answers = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        record_id, numbers = (part.strip() for part in line.split(":", 1))
        if record_id in answers:
            raise ValueError(f"{record_id} is answered twice")
        answers[record_id] = None if numbers == "NONE" else [int(n) for n in numbers.split(",")]
    return answers


def make_record(record_id: str, numbers: list[int] | None, steps: list[str], tasks: list[str] | None,
                judged_at: str) -> dict:
    base = {"reference_steps": steps, "tasks": tasks, "judged_at": judged_at, "bad_numbers": [], "unanswered": []}
    if tasks is None or numbers is None:
        if (tasks is None) != (numbers is None):
            raise ValueError(f"{record_id}: NONE must be given exactly when the model is not usable")
        return base | {"covering_task": [None] * len(steps), "answer": None, "check": NO_MODEL}
    if len(numbers) != len(steps):
        raise ValueError(f"{record_id}: {len(numbers)} answers for {len(steps)} reference steps")
    if any(not 0 <= n <= len(tasks) for n in numbers):
        raise ValueError(f"{record_id}: a task number is outside 0..{len(tasks)}")
    covering = [tasks[n - 1] if n else None for n in numbers]
    answer = {"steps": [{"step": i, "task": n or None, "reason": ""} for i, n in enumerate(numbers, start=1)]}
    return base | {"covering_task": covering, "answer": answer, "check": "ok"}


def build(config: dict) -> dict[str, dict]:
    key = load_key(config)
    runs, conditions = config["final_run"]["evaluation"]["runs"], config["final_run"]["evaluation"]["conditions"]
    path = answers_path(config)
    answers = read_answers(path)
    settings = {"judge": JUDGE, "rules": config["final_run"]["evaluation"]["extra_analyses"]["coverage_prompt"],
                "answers_file": config["final_run"]["evaluation"]["extra_analyses"]["coverage_answers"],
                "answers_sha256": lf_file_sha256(path), "key_sha256": config["final_run"]["key_sha256"]}
    judged_at = datetime.now(timezone.utc).isoformat()
    out, used = {}, set()
    for run_id in runs:
        rep = run_id.rsplit("rep", 1)[1]
        records = {}
        for condition in conditions:
            for cid in key["case_ids"]:
                answer_id = f"{rep}|{condition}|{cid}"
                if answer_id not in answers:
                    raise ValueError(f"{answer_id} has no answer")
                used.add(answer_id)
                case_dir = project_path(config["final_run"]["runs_dir"]) / run_id / condition / cid
                records[f"{condition}/{cid}"] = make_record(
                    answer_id, answers[answer_id], reference_steps(config, key["items"][cid]["base"]),
                    model_tasks(case_dir, config), judged_at)
        out[run_id] = {"run_id": run_id, "settings": settings, "records": records}
    extra = set(answers) - used
    if extra:
        raise ValueError(f"answers for diagrams outside the study: {sorted(extra)}")
    return out


def agreement(claude: dict[str, dict], groq_dir: Path) -> dict:
    """Step-level agreement on covered / not covered, on the diagrams both judges answered."""
    a, b, same_task, records = [], [], 0, 0
    for run_id, data in claude.items():
        path = groq_dir / f"{run_id}.json"
        if not path.exists():
            continue
        groq = json.loads(path.read_text(encoding="utf-8"))["records"]
        for record_id, g in groq.items():
            c = data["records"][record_id]
            if g["check"] != "ok" or c["check"] != "ok":
                continue
            records += 1
            for ct, gt in zip(c["covering_task"], g["covering_task"]):
                a.append("covered" if ct else "not")
                b.append("covered" if gt else "not")
                same_task += ct is not None and ct == gt
    n = len(a)
    agree = sum(x == y for x, y in zip(a, b))
    return {"diagrams": records, "steps": n, "agreement": round(agree / n, 4) if n else None,
            "kappa": round(cohen_kappa(list(zip(b, a))), 4) if n else None,
            "claude_covered": a.count("covered"), "groq_covered": b.count("covered"), "same_task": same_task}


def main(config: dict | None = None) -> dict:
    config = config or load_config()
    try:
        data = build(config)
    except ValueError as e:
        raise SystemExit(f"Not built: {e}")
    out = coverage_dir(config)
    out.mkdir(parents=True, exist_ok=True)
    for run_id, run in data.items():
        (out / f"{run_id}.json").write_text(json.dumps(run, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"Saved {out / (run_id + '.json')} ({len(run['records'])} records)")
    groq_dir = project_path(results_path(config["final_run"]["evaluation"]["extra_analyses"]["coverage_groq_dir"]))
    check = agreement(data, groq_dir)
    (out / "agreement_with_groq.json").write_text(json.dumps(check, indent=2) + "\n", encoding="utf-8")
    print(f"Agreement with the Groq judge: {check}")
    return {"runs": data, "agreement": check}


if __name__ == "__main__":
    main()
