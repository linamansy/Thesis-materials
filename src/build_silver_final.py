"""Final run: build the silver legal reference ONCE for the frozen final J2 file (27 descriptions of data/final_cases).

Nothing new is decided here: it is Study 2's builder (src/build_silver_study2.py, Study2SilverBuilder) run on a COPY
of the config whose Study 2 entries point at the final run:
  - frozen file    = data/retrieval_study2_corpus/dense/frozen_dense_final_J2.json (checked against its manifest first)
  - cases          = data/final_cases (the description of each case id of key.json)
  - output         = final_run.silver_path (never overwritten; resumable through its .partial.jsonl scratch file)
The annotator, prompt and settings are unchanged (config.yaml silver section: openai/gpt-oss-120b on Groq,
temperature 0; prompts/silver_annotation_prompt.txt). It reads only the description and the frozen paragraph text,
never a generated model, a C3 output or a reference model. Labels are SILVER (AI-made): provisional, never gold.

The stored frozen_retrieval_sha256 is the SHA-256 of the frozen file after CRLF -> LF (the Study 2 builder's method);
src/evaluate_final.py checks it against the same file.

It calls the Groq API: run it only on a "REAL RUN" instruction.
    .venv\\Scripts\\python.exe -m src.build_silver_final [--retry-failed | --accept-failed]
"""

import argparse
import copy
import json
from datetime import datetime, timezone
from pathlib import Path

from src.agents.silver_annotator import SilverAnnotator
from src.build_silver_reference import ModelMismatchError, create_annotator_llm
from src.build_silver_study2 import Study2SilverBuilder, lf_sha256, start_problems
from src.config import load_config, project_path
from src.final_cases import load_key
from src.llm.base_llm import LLMUnavailableError
from src.logger import RunLogger
from src.stage_gates import git_committed

LOG_CONDITION = "SILVER_final"
SCRIPT_PATH = Path(__file__)


def final_silver_view(config: dict) -> dict:
    """A copy of the config in which Study 2's silver entries point at the final run (the config is not changed)."""
    from src.run_final import load_retrieval
    from scripts.final_retrieval import frozen_paths
    load_retrieval(config)                                   # the frozen file equals its manifest and has every case
    frozen_path = frozen_paths(config)[0]
    view = copy.deepcopy(config)
    view["study2_run"]["frozen_retrieval"] = str(frozen_path)
    view["study2_run"]["frozen_sha256"] = lf_sha256(frozen_path)
    # Silver covers every case of the frozen file (FIX_LOG M72): for the final study that is exactly key.json's cases;
    # for the extra study it also covers final_run.excluded_case_ids, whose silver is then simply not used.
    load_key(config)                                         # key and description hashes checked
    view["study2_cases"]["ids"] = list(json.loads(frozen_path.read_text(encoding="utf-8"))["cases"])
    view["study2_eval"]["silver_path"] = config["final_run"]["silver_path"]
    view["paths"]["cases"] = config["final_run"]["cases_dir"]
    return view


def final_start_problems(config: dict, check_committed=git_committed) -> list[str]:
    """Study 2's start checks on the final view, plus: this script is committed and unchanged."""
    try:
        view = final_silver_view(config)
    except ValueError as e:
        return [str(e)]
    problems = start_problems(view, check_committed)
    reason = check_committed(SCRIPT_PATH)
    if reason:
        problems.append(f"this script must be the committed, unchanged file: {reason}")
    return problems


class FinalSilverBuilder(Study2SilverBuilder):
    """Study 2's builder; the only difference: a case whose J2 set is empty (J2 may keep 0 paragraphs) is written with
    no passages and no steps (Study 2's assemble expects at least one pair per case)."""

    def assemble(self, pairs, done, failed):
        all_ids, with_pairs = self.case_ids, {c for c, _ in pairs}
        self.case_ids = [c for c in all_ids if c in with_pairs]
        try:
            data = super().assemble(pairs, done, failed)
        finally:
            self.case_ids = all_ids
        empty = {"annotated_at": None, "system_fingerprints": [], "passages": [], "required_steps": [],
                 "possible_steps": []}
        data["cases"] = {c: data["cases"].get(c, empty) for c in all_ids}
        data["n_cases"] = len(all_ids)
        data["cases_without_passages"] = [c for c in all_ids if c not in with_pairs]
        return data


def make_builder(config: dict, llm, log_dir: Path, stamp: str, check_committed=git_committed, commit=None):
    view = final_silver_view(config)
    logger = RunLogger(log_dir, LOG_CONDITION, f"silver_{stamp}")
    expected_model = None if config["model"]["provider"] == "mock" else config["silver"]["model"]
    extra = {"commit": commit} if commit else {}
    return FinalSilverBuilder(view, SilverAnnotator(llm, logger), expected_model,
                               log_dir / f"{LOG_CONDITION}_events_{stamp}.jsonl",
                               check_committed=check_committed, **extra)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Build the final-run silver reference (resumable; REAL RUN only).")
    flags = parser.add_mutually_exclusive_group()
    flags.add_argument("--retry-failed", action="store_true", help="annotate ONLY the FAILED pairs again")
    flags.add_argument("--accept-failed", action="store_true", help="write the output with the FAILED pairs in it")
    args = parser.parse_args(argv)
    config = load_config()
    problems = final_start_problems(config)
    if problems:
        raise SystemExit("Not started:\n  " + "\n  ".join(problems))
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    builder = make_builder(config, create_annotator_llm(config), project_path(config["paths"]["logs"]), stamp)
    try:
        data = builder.build(retry_failed=args.retry_failed, accept_failed=args.accept_failed)
    except LLMUnavailableError as e:
        raise SystemExit(f"Stopped (API error, this pair was NOT saved): {e}\n"
                         f"Finished pairs are in {builder.scratch_path}; run the same command again later.")
    except ModelMismatchError as e:
        raise SystemExit(f"Stopped (model mismatch, this pair was NOT saved): {e}")
    if data is None:
        raise SystemExit(1)
    print(f"Final silver: {data['n_cases']} cases, {data['n_pairs']} pairs, {data['n_failed']} FAILED")
    print("labels:", data["label_counts"])
    print(f"required steps: {sum(len(c['required_steps']) for c in data['cases'].values())}")
    print(f"Saved {builder.output_path}")


if __name__ == "__main__":
    main()
