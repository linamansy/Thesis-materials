"""Check A of the split mediation (docs/prereg_mediation_s2_20nov.md, attempt 2, FROZEN 20 Nov 2026): the two agents
(ApplicabilityAgentS, then RequirementAgentS, run by OrchestratorS) on FV-J's 70 processes. It calls the OpenAI API
(gpt-6-luna): run it only on a "REAL RUN" instruction.

Inputs are exactly those of FV-J's M2 arm (docs/prereg_c3s_m2_19nov.md): the frozen FV-J J2 file, Deviation 1
(J2's set + the item's own key paragraph), scripts/fvg_mediation.build_runs (38 items + 32 plain bases), gpt-6-luna
with seed mediation_s.run_seed (42 = M2's run 1), ONE run. Retrieval is not repeated.

Before anything runs (a failed check stops with "Not started"): the prereg has its frozen SHA-256; the two agent
prompts, the requirement-check prompt and the block template match theirs; fvj_check's own setup passes (key,
descriptions, J2 prompts); the frozen FV-J retrieval exists and matches its manifest.

Output: mediation_s.output_dir/<UTC time>/M2S/run1/runs/<run id>.json (+ logs/) and summary.json. This is the layout
scripts/fvg_overapply.py --check fvj_check expects (--mediation <folder>/M2S). --resume <folder> continues a stopped
run: processes with a saved file are not called again.

Run from the project root:
    .venv\\Scripts\\python.exe -m scripts.mediation_s_run [--resume <folder>]
"""

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from scripts import fvj_run
from scripts.fvg_mediation import build_runs
from scripts.run_mediation_c3s import run_all
from src.config import load_config, project_path
from src.mediation.c3s_block import load_template
from src.orchestrator_s import OrchestratorS
from src.retrieval.dense_rag_sets import lf_sha256, load_frozen
from src.retrieval.embedding_cache import file_sha256
from src.retrieval.passage import load_passages

SECTION = "mediation_s"


def check_setup(config: dict):
    """Every check that needs no model call. Returns the FV-J set. Raises ValueError on any difference."""
    spec = config[SECTION]
    for path, sha in ((spec["prereg"], spec["prereg_sha256"]),
                      (spec["applicability_prompt"], spec["applicability_prompt_sha256"]),
                      (spec["requirement_prompt"], spec["requirement_prompt_sha256"]),
                      (spec["faithful"]["prompt"], spec["faithful"]["prompt_sha256"]),
                      (config["c3s"]["block_template"], config["c3s"]["block_template_sha256"])):
        if lf_sha256(project_path(path)) != sha:
            raise ValueError(f"{path} differs from its frozen SHA-256 {sha}")
    if spec["inputs"] != fvj_run.SECTION:
        raise ValueError(f"mediation_s.inputs must be {fvj_run.SECTION}, found {spec['inputs']}")
    return fvj_run.check_setup(config)


def make_orchestrator(config: dict, llm, log_dir: Path, run_name: str) -> OrchestratorS:
    from src.agents.applicability_agent_s import ApplicabilityAgentS
    from src.agents.requirement_agent_s import RequirementAgentS
    from src.logger import RunLogger
    from src.retrieval.text_processing import load_stopwords

    spec, c3s = config[SECTION], config["c3s"]

    def part(name: str) -> int:
        return 1 + len(list(Path(log_dir).glob(f"{name}_*.jsonl")))

    applicability = ApplicabilityAgentS(llm, RunLogger(log_dir, "MEDS_APPLICABILITY", run_name,
                                                       part=part("MEDS_APPLICABILITY")),
                                        template_path=project_path(spec["applicability_prompt"]))
    requirement = RequirementAgentS(llm, RunLogger(log_dir, "MEDS_REQUIREMENT", run_name,
                                                   part=part("MEDS_REQUIREMENT")),
                                    template_path=project_path(spec["requirement_prompt"]))
    stopwords = load_stopwords(config["retrieval"]["stopwords_language"], project_path(config["paths"]["nltk_data"]))
    return OrchestratorS(applicability, requirement, stopwords, c3s["key_fact_min_share"],
                         c3s["requirement_max_sentences"], spec["requirement_max_words"],
                         c3s["requirement_banned_phrases"])


def main(argv: list[str] | None = None, llm_for_seed=None) -> dict:
    parser = argparse.ArgumentParser(description="Split mediation, Check A on FV-J (REAL RUN only).")
    parser.add_argument("--resume", help="an earlier output folder to continue")
    args = parser.parse_args(argv)
    config = load_config()
    spec, fvj_spec = config[SECTION], config[fvj_run.SECTION]
    try:
        fvj = check_setup(config)
        frozen_path, manifest_path = fvj_run.frozen_paths(config)
        if not frozen_path.exists():
            raise ValueError("the FV-J retrieval is not frozen: run scripts.fvj_run retrieval first")
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        if file_sha256(frozen_path) != manifest["sha256"]:
            raise ValueError(f"{frozen_path} differs from its manifest SHA-256")
        lists = fvj_run.decider_lists(fvj, load_frozen(frozen_path)[0], fvj_spec)
    except ValueError as e:
        sys.exit(f"Not started: {e}")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out_dir = Path(args.resume) if args.resume else project_path(spec["output_dir"]) / stamp
    corpus = {p.id: p for p in load_passages(project_path(config["study2_corpus"]["passages"]))}
    runs = build_runs(fvj, lists, corpus)
    template = load_template(project_path(config["c3s"]["block_template"]))
    llm = (llm_for_seed or fvj_run.openai_for_seed(config))(spec["run_seed"])
    folder = out_dir / spec["arm"] / "run1"
    orchestrator = make_orchestrator(config, llm, folder / "logs", out_dir.name)
    outputs = run_all(runs, orchestrator, template, folder)
    summary = {"prereg": spec["prereg"], "prereg_sha256": spec["prereg_sha256"],
               "retrieval_sha256": manifest["sha256"], "decider_inputs": fvj_spec.get("decider_inputs", "j2"),
               "seed": spec["run_seed"], "processes": len(runs), "model": getattr(llm, "model", None),
               "calls": getattr(llm, "calls", None), "tokens": getattr(llm, "total_tokens", None),
               "requirement_calls": sum(o.get("requirement_calls", 0) for o in outputs.values()),
               "answer_failed": sorted(k for k, o in outputs.items() if o["answer_failed"])}
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(f"\nSaved in {out_dir}\ncalls {summary['calls']}, tokens {summary['tokens']}, "
          f"requirement calls {summary['requirement_calls']}")
    return outputs


if __name__ == "__main__":
    main()
