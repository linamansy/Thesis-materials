"""Study 2: build the silver legal reference ONCE for the main frozen SR retrieval (243 case-passage pairs, 13 cases).

What it does (docs/ANALYSIS_PLAN_STUDY2_ADDENDUM.md section 10): for every case of study2_cases.ids and every passage
of that case in study2_run.frozen_retrieval, Study 1's SilverAnnotator (src/agents/silver_annotator.py) labels the
passage applicable / not_applicable / indeterminate / irrelevant and lists the process steps it requires. The model,
prompt and settings are Study 1's, unchanged: config.yaml silver section (openai/gpt-oss-120b on Groq, temperature 0,
max_tokens 5000) and prompts/silver_annotation_prompt.txt. Code then does what Study 1's builder does: checks every
evidence quote against the description (QuoteChecker), keeps required_steps only for "applicable" and possible_steps
only for "indeterminate", and lists each case's required and possible steps with their passage id.

The annotator reads ONLY the case description (paths.cases/<id>/description.txt) and the frozen passage text. It never
reads a C1/C2/C3 output, a PMo reference model or a held-out target. The Study 1 silver (paths.silver_reference) is
never opened, and the output may not be that file.

Safety rules:
  - Refuses to start if the frozen file's SHA-256 after CRLF -> LF differs from study2_run.frozen_sha256, if the
    prompt file or this script is not committed or has uncommitted changes, or if the output file already exists
    (never overwritten). The git commit (git rev-parse HEAD) is stored in the output.
  - One call per pair. After every finished pair, its record is appended to a scratch file next to the output
    (<output name>.partial.jsonl; first line = the settings). A rerun of the same command skips the pairs in the
    scratch file and never changes them; it refuses a scratch file made with other settings (frozen file, prompt,
    model, temperature, max_tokens, pair retry rule). A last line cut off by a crash is removed (that pair was not
    finished).
  - Rate limits and API errors: GroqLLM waits as Groq asks on 429 (not a failure) and retries server errors and
    timeouts (2, 4, 8, ... s, silver.groq_api_max_retries times). If a call still fails, the pair is tried again up
    to PAIR_MAX_ATTEMPTS times in all, waiting PAIR_RETRY_WAITS seconds in between. A pair that keeps failing, or
    whose answer is invalid JSON after BaseAgent's one retry (as in Study 1), is recorded with label FAILED and no
    steps; a label is never invented. Every wait, error and failure is written to an events log.
  - FAILED pairs are excluded from RQ3 and silver-dependent measures; their number is reported.
  - If any pair is FAILED at the end, the output is NOT written: the number and ids of the FAILED pairs are printed
    and the scratch file is kept. Then either
      --retry-failed   annotate ONLY the FAILED pairs again (same rules; the new record is appended to the scratch
                       file and keeps the earlier failed attempts in earlier_failures), or
      --accept-failed  write the output with the FAILED pairs in it (header: accepted_failed true, failed_pair_ids).
    Both need every pair to be in the scratch file. Without a flag nothing about FAILED pairs changes.
  - Errors that are not about one pair stop the whole build WITHOUT recording the pair, so it can be resumed later:
    the daily limit (Groq asks for a wait above silver.groq_max_rate_limit_wait_seconds), a wrong or missing key or an
    unknown model (HTTP 401, 403, 404), and an answer from another model than silver.model (ModelMismatchError).
  - The API key is read by GroqLLM from the environment (.env, GROQ_API_KEY); it is never printed or stored.
  - When every pair is in the scratch file, the output is written once (exclusive create).

Labels are SILVER (AI-made, not checked by a human): provisional, never gold. RQ3 is agreement with a stronger model.

Logs: results/logs/SILVER_study2_sr_silver_<UTC time>.jsonl (every LLM call, by RunLogger) and
      results/logs/SILVER_study2_sr_events_<UTC time>.jsonl (waits, API errors, FAILED pairs, stops).

Run from the project root:  .venv\\Scripts\\python.exe -m src.build_silver_study2 [--retry-failed | --accept-failed]
"""

import argparse
import hashlib
import json
import os
import re
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from src.agents.silver_annotator import SilverAnnotator
from src.build_silver_reference import STATUS, ModelMismatchError, create_annotator_llm, sha256
from src.config import load_config, project_path
from src.llm.base_llm import LLMUnavailableError
from src.logger import RunLogger
from src.mediation.quote_checker import QuoteChecker
from src.stage_gates import git_committed

LOG_CONDITION = "SILVER_study2_sr"
FAILED = "FAILED"                 # label of a pair that has no answer; never a real label
PAIR_MAX_ATTEMPTS = 3             # calls per pair when the API keeps failing (each call has GroqLLM's own retries)
PAIR_RETRY_WAITS = (60, 120)      # seconds to wait before pair attempt 2 and 3
# LLMUnavailableError messages of src/llm/groq_llm.py that stop the whole build (the pair is not recorded): the daily
# limit, and a wrong key / no access / unknown model. Every other message is retried per pair, then FAILED.
# tests/test_build_silver_study2.py checks every message the client can raise, so a changed message breaks a test.
STOP_ERROR_PATTERNS = (r"^Groq rate limit: asked to wait ",
                       r"^Groq API error \(not retried\): HTTP (401|403|404)\b")
SETTINGS_KEYS = ("frozen_retrieval_path", "frozen_retrieval_sha256", "prompt_path", "prompt_sha256",
                 "annotator_provider", "annotator_model", "temperature", "max_tokens", "pair_max_attempts",
                 "pair_retry_waits")
SCRIPT_PATH = Path(__file__)


def is_stop_error(error: Exception) -> bool:
    """True if this API error stops the whole build; False if the pair is tried again (then recorded FAILED)."""
    return any(re.search(pattern, str(error)) for pattern in STOP_ERROR_PATTERNS)


def git_head() -> str:
    """The current git commit (git rev-parse HEAD)."""
    return subprocess.run(["git", "rev-parse", "HEAD"], cwd=SCRIPT_PATH.parent, capture_output=True, text=True,
                          check=True).stdout.strip()


def lf_sha256(path: Path) -> str:
    """SHA-256 after CRLF -> LF (the same function as src/run_study2.lf_sha256, which imports torch)."""
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def start_problems(config: dict, check_committed: Callable[[Path], str | None] = git_committed) -> list[str]:
    """Every reason not to start (empty list = may start). Reads only the frozen file; never the Study 1 silver."""
    output = project_path(config["study2_eval"]["silver_path"]).resolve()
    study1 = project_path(config["paths"]["silver_reference"]).resolve()
    frozen = project_path(config["study2_run"]["frozen_retrieval"])
    prompt = project_path(config["paths"]["silver_prompt"])
    problems = []
    if output == study1 or output.parent == study1.parent:
        problems.append(f"the output {output} is the Study 1 silver or in its folder; Study 1 files stay untouched")
    if output.exists():
        problems.append(f"{output} already exists; it is never overwritten (build a new file instead)")
    sha = lf_sha256(frozen)
    if sha != config["study2_run"]["frozen_sha256"]:
        problems.append(f"the frozen file {frozen} differs from study2_run.frozen_sha256 "
                        f"({sha} != {config['study2_run']['frozen_sha256']})")
    reason = check_committed(prompt)
    if reason:
        problems.append(f"the silver prompt must be the committed, unchanged file: {reason}")
    reason = check_committed(SCRIPT_PATH)
    if reason:
        problems.append(f"this script must be the committed, unchanged file: {reason}")
    case_ids = json.loads(frozen.read_text(encoding="utf-8"))["cases"].keys()
    if set(case_ids) != set(config["study2_cases"]["ids"]):
        problems.append("the frozen file must contain exactly the cases of study2_cases.ids")
    return problems


class Study2SilverBuilder:
    """One call per case-passage pair of the main frozen SR file, saved pair by pair, resumable."""

    def __init__(self, config: dict, annotator: SilverAnnotator, expected_model: str | None,
                 events_path: Path, sleep: Callable[[float], None] = time.sleep,
                 check_committed: Callable[[Path], str | None] = git_committed,
                 commit: Callable[[], str] = git_head):
        """expected_model: silver.model; every answer must come from it (None = not checked, mock tests)."""
        paths, silver = config["paths"], config["silver"]
        self.config = config
        self.annotator = annotator
        self.llm = annotator.llm
        self.expected_model = expected_model
        self.events_path = Path(events_path)
        self.sleep = sleep
        self.check_committed = check_committed
        self.commit = commit
        self.output_path = project_path(config["study2_eval"]["silver_path"])
        self.scratch_path = self.output_path.with_name(self.output_path.stem + ".partial.jsonl")
        self.frozen_path = project_path(config["study2_run"]["frozen_retrieval"])
        self.prompt_path = project_path(paths["silver_prompt"])
        self.cases_dir = project_path(paths["cases"])
        self.description_file = paths["case_description_file"]
        self.case_ids = list(config["study2_cases"]["ids"])
        self.settings = {"frozen_retrieval_path": config["study2_run"]["frozen_retrieval"],
                         "frozen_retrieval_sha256": config["study2_run"]["frozen_sha256"],
                         "prompt_path": paths["silver_prompt"], "prompt_sha256": sha256(self.prompt_path),
                         "annotator_provider": silver["provider"], "annotator_model": silver["model"],
                         "temperature": silver["temperature"], "max_tokens": silver["max_tokens"],
                         "pair_max_attempts": PAIR_MAX_ATTEMPTS, "pair_retry_waits": list(PAIR_RETRY_WAITS)}
        self.quotes = QuoteChecker()

    # ---------- inputs ----------

    def pairs(self) -> list[tuple[str, dict]]:
        """(case id, passage) for every pair, in study2_cases order and by rank."""
        cases = json.loads(self.frozen_path.read_text(encoding="utf-8"))["cases"]
        result = []
        for case_id in self.case_ids:
            passages = sorted(cases[case_id]["passages"], key=lambda p: p["rank"])
            ids = [p["passage_id"] for p in passages]
            if len(ids) != len(set(ids)):
                raise ValueError(f"case {case_id}: a passage id appears twice in the frozen file")
            result += [(case_id, p) for p in passages]
        return result

    def description(self, case_id: str) -> str:
        return (self.cases_dir / case_id / self.description_file).read_text(encoding="utf-8")

    # ---------- scratch file (one line per finished pair) ----------

    def load_scratch(self) -> dict[tuple[str, str], dict]:
        """{(case id, passage id): record} of the finished pairs; writes the settings line on the first start.
        A pair may appear again only after a FAILED record (--retry-failed); the last record counts."""
        if not self.scratch_path.exists():
            self.scratch_path.parent.mkdir(parents=True, exist_ok=True)
            self.append({"settings": self.settings, "created_at": now(), "git_commit": self.commit()})
            return {}
        raw = self.scratch_path.read_bytes()
        if raw and not raw.endswith(b"\n"):   # the last pair was cut off while being written: not finished
            cut = raw.rfind(b"\n") + 1
            self.scratch_path.write_bytes(raw[:cut])
            self.event("scratch_tail_removed", removed_bytes=len(raw) - cut)
            raw = raw[:cut]
        lines = raw.decode("utf-8").splitlines()
        header = json.loads(lines[0])
        if header.get("settings") != self.settings:
            changed = [k for k in SETTINGS_KEYS if header.get("settings", {}).get(k) != self.settings[k]]
            raise ValueError(f"the scratch file {self.scratch_path} was made with other settings "
                             f"({', '.join(changed)}); finish it with those settings or start a new output")
        records = {}
        for line in lines[1:]:
            record = json.loads(line)
            key = (record["case_id"], record["passage_id"])
            if key in records and records[key]["label"] != FAILED:
                raise ValueError(f"the scratch file has a second record for the finished pair {key}")
            records[key] = record
        return records

    def append(self, record: dict) -> None:
        """One JSON line, flushed to disk at once, so a crash loses at most the pair being written."""
        with self.scratch_path.open("a", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
            f.flush()
            os.fsync(f.fileno())

    def event(self, kind: str, **fields) -> None:
        self.events_path.parent.mkdir(parents=True, exist_ok=True)
        with self.events_path.open("a", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps({"timestamp": now(), "event": kind, **fields}, ensure_ascii=False) + "\n")

    # ---------- one pair ----------

    def check_model(self) -> None:
        """Stop if the API's last answer came from another model than silver.model (as in Study 1)."""
        served = self.llm.model_for_log
        if self.expected_model and served != self.expected_model:
            raise ModelMismatchError(f"the API answered with model {served!r}, but silver.model in config.yaml "
                                     f"is {self.expected_model!r}")

    def annotate_pair(self, case_id: str, description: str, passage: dict) -> dict:
        """The record of one pair: the annotator's answer, or label FAILED. Stop errors are raised, not recorded."""
        pair = {"case_id": case_id, "rank": passage["rank"], "passage_id": passage["passage_id"]}
        api_errors = []
        for attempt in range(1, PAIR_MAX_ATTEMPTS + 1):
            waits_before = len(getattr(self.llm, "rate_limit_waits", []))
            retries_before = len(getattr(self.llm, "retry_waits", []))
            try:
                out = self.annotator.run(case_id=case_id, description=description,
                                         passage_id=passage["passage_id"], passage_text=passage["text"])
            except LLMUnavailableError as e:
                if is_stop_error(e):
                    self.event("stop", **pair, attempt=attempt, error=str(e))
                    raise
                api_errors.append({"attempt": attempt, "at": now(), "error": str(e)})
                self.event("api_error", **pair, attempt=attempt, error=str(e))
                if attempt < PAIR_MAX_ATTEMPTS:
                    self.sleep(PAIR_RETRY_WAITS[attempt - 1])
                continue
            self.check_model()   # before anything of this pair is saved
            for wait in getattr(self.llm, "rate_limit_waits", [])[waits_before:]:
                self.event("rate_limit_wait", **pair, attempt=attempt, wait_seconds=wait)
            for wait in getattr(self.llm, "retry_waits", [])[retries_before:]:
                self.event("server_error_retry", **pair, attempt=attempt, wait_seconds=wait)
            base = {**pair, "annotated_at": now(), "attempts": attempt, "api_errors": api_errors,
                    "served_model": self.llm.model_for_log,
                    "system_fingerprint": getattr(self.llm, "last_system_fingerprint", None)}
            if out is None:   # invalid JSON after BaseAgent's one retry, as in Study 1 (there: annotation_failed)
                self.event("failed", **pair, reason="invalid_json")
                return {**base, **self.failed_fields("invalid_json")}
            data = out.model_dump()
            if data["label"] != "applicable":
                data["required_steps"] = []
            if data["label"] != "indeterminate":
                data["possible_steps"] = []
            data["evidence_found"] = [self.quotes.found(q, description) for q in data["evidence"]]
            return {**base, **data}
        self.event("failed", **pair, reason="api_error")
        return {**pair, "annotated_at": now(), "attempts": PAIR_MAX_ATTEMPTS, "api_errors": api_errors,
                "served_model": None, "system_fingerprint": None, **self.failed_fields("api_error")}

    @staticmethod
    def failed_fields(reason: str) -> dict:
        return {"label": FAILED, "failure": reason, "facts": [], "reason": None, "required_steps": [],
                "possible_steps": [], "evidence": [], "evidence_found": []}

    # ---------- whole build ----------

    def build(self, retry_failed: bool = False, accept_failed: bool = False) -> dict | None:
        """Annotate every unfinished pair (or, with retry_failed, only the FAILED pairs); write the output once all
        pairs are done and none is FAILED (or accept_failed). Returns the output data, or None if not written."""
        if retry_failed and accept_failed:
            raise ValueError("use --retry-failed or --accept-failed, not both")
        problems = start_problems(self.config, self.check_committed)
        if problems:
            raise ValueError("; ".join(problems))
        done = self.load_scratch()
        pairs = self.pairs()
        missing = [(c, p) for c, p in pairs if (c, p["passage_id"]) not in done]
        if (retry_failed or accept_failed) and missing:
            raise ValueError(f"{len(missing)} pairs are not annotated yet; run without a flag first")
        if retry_failed:
            todo = [(c, p) for c, p in pairs if done[(c, p["passage_id"])]["label"] == FAILED]
        elif accept_failed:
            todo = []
        else:
            todo = missing
        print(f"{len(pairs)} pairs, {len(done)} already in {self.scratch_path.name}, {len(todo)} to annotate"
              + (" (FAILED pairs only)" if retry_failed else ""))
        descriptions = {}
        for n, (case_id, passage) in enumerate(todo, start=1):
            if case_id not in descriptions:
                descriptions[case_id] = self.description(case_id)
            key = (case_id, passage["passage_id"])
            record = self.annotate_pair(case_id, descriptions[case_id], passage)
            if retry_failed:   # keep what happened before: the earlier FAILED records of this pair
                earlier = done[key]
                record["earlier_failures"] = earlier.get("earlier_failures", []) + [
                    {k: earlier[k] for k in ("annotated_at", "attempts", "failure", "api_errors")}]
            self.append(record)
            done[key] = record
            print(f"  [{n}/{len(todo)}] {case_id} {passage['passage_id']}: {record['label']}")
        # FAILED pairs are excluded from RQ3 and silver-dependent measures; their number is reported.
        failed = [f"{c}/{p['passage_id']}" for c, p in pairs if done[(c, p["passage_id"])]["label"] == FAILED]
        if failed and not accept_failed:
            print(f"{len(failed)} FAILED pairs: {', '.join(failed)}\nOutput NOT written; the scratch file "
                  f"{self.scratch_path} is kept. Run again with --retry-failed or --accept-failed.")
            return None
        data = self.assemble(pairs, done, failed)
        with self.output_path.open("x", encoding="utf-8") as f:   # "x": fails if the file exists
            f.write(json.dumps(data, indent=2, ensure_ascii=False))
        return data

    def assemble(self, pairs: list[tuple[str, dict]], done: dict[tuple[str, str], dict], failed: list[str]) -> dict:
        """The output file: the settings, then per case its passages (by rank) and its required/possible steps."""
        header = json.loads(self.scratch_path.read_text(encoding="utf-8").splitlines()[0])
        cases = {}
        for case_id in self.case_ids:
            records = [done[(c, p["passage_id"])] for c, p in pairs if c == case_id]
            passages = [{k: v for k, v in r.items() if k not in ("case_id", "served_model")} for r in records]
            cases[case_id] = {
                "annotated_at": max(r["annotated_at"] for r in records),
                "system_fingerprints": sorted({r["system_fingerprint"] for r in records if r["system_fingerprint"]}),
                "passages": passages,
                "required_steps": [{"passage_id": r["passage_id"], **s} for r in records for s in r["required_steps"]],
                "possible_steps": [{"passage_id": r["passage_id"], **s} for r in records for s in r["possible_steps"]],
            }
        records = [done[(c, p["passage_id"])] for c, p in pairs]
        labels = [r["label"] for r in records]
        return {"status": STATUS,
                "study": "Study 2, main frozen SR retrieval (study2_run.frozen_retrieval), study2_cases.ids",
                "created_at": header["created_at"], "completed_at": now(),
                "git_commit": self.commit(), "git_commit_at_start": header.get("git_commit"),
                **self.settings,
                "frozen_retrieval_sha256_method": "SHA-256 of the file after CRLF -> LF (= study2_run.frozen_sha256)",
                "annotation_dates": sorted({r["annotated_at"][:10] for r in records}),
                "n_cases": len(cases), "n_pairs": len(records), "n_failed": len(failed),
                # FAILED pairs are excluded from RQ3 and silver-dependent measures; their number is reported.
                "accepted_failed": bool(failed), "failed_pair_ids": failed,
                "label_counts": {label: labels.count(label) for label in sorted(set(labels))},
                "cases": cases}


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Build the Study 2 silver reference (resumable).")
    flags = parser.add_mutually_exclusive_group()
    flags.add_argument("--retry-failed", action="store_true", help="annotate ONLY the FAILED pairs again")
    flags.add_argument("--accept-failed", action="store_true", help="write the output with the FAILED pairs in it")
    args = parser.parse_args(argv)
    config = load_config()
    problems = start_problems(config)
    if problems:
        raise SystemExit("Not started:\n  " + "\n  ".join(problems))
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    log_dir = project_path(config["paths"]["logs"])
    logger = RunLogger(log_dir, LOG_CONDITION, f"silver_{stamp}")
    llm = create_annotator_llm(config)   # GroqLLM reads GROQ_API_KEY from .env; the key is never printed
    expected_model = None if config["model"]["provider"] == "mock" else config["silver"]["model"]
    builder = Study2SilverBuilder(config, SilverAnnotator(llm, logger), expected_model,
                                  log_dir / f"{LOG_CONDITION}_events_{stamp}.jsonl")
    try:
        data = builder.build(retry_failed=args.retry_failed, accept_failed=args.accept_failed)
    except LLMUnavailableError as e:
        raise SystemExit(f"Stopped (API error, this pair was NOT saved): {e}\n"
                         f"Finished pairs are in {builder.scratch_path}; run the same command again later.")
    except ModelMismatchError as e:
        raise SystemExit(f"Stopped (model mismatch, this pair was NOT saved): {e}")
    if data is None:
        raise SystemExit(1)   # FAILED pairs: output not written (printed above)
    print(f"Study 2 silver: {data['n_cases']} cases, {data['n_pairs']} pairs, {data['n_failed']} FAILED, "
          f"annotator {data['annotator_provider']}/{data['annotator_model']}, annotated on "
          f"{', '.join(data['annotation_dates'])}")
    print("labels:", data["label_counts"])
    print(f"required steps: {sum(len(c['required_steps']) for c in data['cases'].values())}")
    print(f"Saved {builder.output_path}  ({STATUS})")


if __name__ == "__main__":
    main()
