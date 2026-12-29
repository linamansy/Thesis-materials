"""Runner of the FINAL pipeline (FIX_LOG Milestone 51): C1, C2 and C3 with BPMNGen's own OpenAI class (gpt-6-luna).

The three conditions differ ONLY in the knowledge block, as in Study 1 and 2, and use ONE retrieval:
  C1  "No domain knowledge provided."  (prompts/c1_no_knowledge.txt)
  C2  the paragraphs J2 found for the case, verbatim in rank order, "[passage id] text" (an empty J2 set gives C1's text)
  C3  the SAME paragraphs mediated by the split mediation: OrchestratorS = ApplicabilityAgentS (applies / may apply /
      does not apply), then RequirementAgentS (what the business must do), the five code checks, and the block layout of
      config.yaml c3s.block_template ("REQUIREMENTS THAT APPLY" / "RULES THAT MAY APPLY"; always both headings)
Retrieval is never run here: scripts/final_retrieval.py froze J2 once (final_run.retrieval); this runner reads that
file and refuses to start if its SHA-256 differs from its manifest, if a case is missing, or if any frozen prompt
(mediation_s, block template, J2) differs. The generator is src/bpmngen_openai_generator.py; every request is checked
(model, no temperature, BPMNGen's three fixed system messages). Mediation uses the same model (gpt-6-luna, seed 42).

Before a real run, `--check-only` builds BPMNGen's request for C1, C2 and C3 on one case through the harness' dry run
(NO API call) and proves the three requests are identical except for the knowledge block.

Outputs (same layout as Study 1, so src/evaluate.py can read them): results/runs/<run_id>/run_info.json,
<condition>/<case>/{knowledge_block.txt, bpmngen/, generated.bpmn, validation.json}, C3/mediation/<case>.json,
results/logs/<condition>_<run_id>.jsonl (+ _part2 ...). A finished case (validation.json) is never run again; running
the same command resumes. An API / setup error stops the run without recording a result for that case.

Gemma study (THESIS_STUDY=gemma, FIX_LOG M91, src/gemma_run.py): the same runner with mediation AND generator on
Gemma 4 26B-A4B in Ollama (BPMNGen's own Ollama class, as in Study 1); no .env needed.

Run from the project root (needs .env with OPENAI_API_KEY; REAL RUN only):
    .venv\\Scripts\\python.exe -m src.run_final --check-only
    .venv\\Scripts\\python.exe -m src.run_final --condition C1 --repetition 1 [--cases 19 03] [--run-id smoke_final]
"""

import argparse
import copy
import hashlib
import json
import sys
from pathlib import Path

from run_experiment import ExperimentRunner, RunInterrupted, print_summary
from scripts.final_retrieval import frozen_paths
from src.bpmngen_generator import GeneratorSetupError
from src.bpmngen_openai_generator import BPMNGenOpenAIGenerator
from src.config import load_config, project_path
from src.final_cases import case_ids as final_case_ids, description_path
from src.generator import format_passages
from src.llm.base_llm import LLMUnavailableError
from src.logger import RunLogger
from src.mediation.c3s_block import build_block, load_template
from src.prompt_texts import load_no_knowledge_text
from src.retrieval.dense_rag_sets import lf_sha256
from src.retrieval.embedding_cache import file_sha256
from src.retrieval.passage import load_passages
from src.validator import BPMNValidator

CONDITIONS = ("C1", "C2", "C3")
PLACEHOLDER = "<<KNOWLEDGE BLOCK>>"


def settings(config: dict, retrieval_sha: str) -> dict:
    """What must stay the same for every part of every run of the final pipeline (stored in run_info.json)."""
    fr, ms = config["final_run"], config["mediation_s"]
    route = "Ollama, mediation and generator" if fr["generator"].get("provider") == "ollama" else "OpenAI"
    return {"pipeline": f"final (J2 + split mediation + BPMNGen {route})", "generator_model": fr["generator"]["model"],
            "generator_class": f"{fr['generator']['bpmngen_module']}:{fr['generator']['bpmngen_class']}",
            "expected_system_prompt_sha256": fr["generator"]["expected_system_prompt_sha256"],
            "knowledge_label": config["generator"]["knowledge_label"], "mediation_seed": fr["mediation_seed"],
            "retrieval_sha256": retrieval_sha, "dataset_key_sha256": config["final_run"]["key_sha256"],
            "mediation": {"applicability_prompt_sha256": ms["applicability_prompt_sha256"],
                          "requirement_prompt_sha256": ms["requirement_prompt_sha256"],
                          "requirement_max_words": ms["requirement_max_words"],
                          "block_template_sha256": config["c3s"]["block_template_sha256"]},
            "j2": {k: config["dense_rag"]["j2"][k] for k in ("questions_prompt_sha256", "judge_prompt_sha256")}} | (
        {"study": fr["study"]} if fr.get("study", "final") != "final" else {})   # final runs' run_info unchanged


def load_retrieval(config: dict) -> tuple[dict, str]:
    """The frozen J2 file ({case id: {"passages": [...]}}) and its SHA-256, checked against the manifest and the cases."""
    frozen_path, manifest_path = frozen_paths(config)
    if not frozen_path.exists() or not manifest_path.exists():
        raise ValueError("the final retrieval is not frozen yet: run scripts.final_retrieval first")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    sha = file_sha256(frozen_path)
    if sha != manifest["sha256"]:
        raise ValueError(f"{frozen_path} differs from its manifest SHA-256")
    cases = json.loads(frozen_path.read_text(encoding="utf-8"))["cases"]
    missing = [c for c in final_case_ids(config) if c not in cases]
    if missing:
        raise ValueError(f"cases missing from the frozen retrieval: {missing}")
    return cases, sha


def check_setup(config: dict) -> tuple[dict, str]:
    """Every check that needs no model call; returns (frozen cases, retrieval SHA-256). Raises ValueError."""
    ms, c3s, j2 = config["mediation_s"], config["c3s"], config["dense_rag"]["j2"]
    for path, sha in ((ms["applicability_prompt"], ms["applicability_prompt_sha256"]),
                      (ms["requirement_prompt"], ms["requirement_prompt_sha256"]),
                      (c3s["block_template"], c3s["block_template_sha256"]),
                      (j2["questions_prompt"], j2["questions_prompt_sha256"]),
                      (j2["judge_prompt"], j2["judge_prompt_sha256"])):
        if lf_sha256(project_path(path)) != sha:
            raise ValueError(f"{path} differs from its frozen SHA-256 {sha}")
    cases, sha = load_retrieval(config)
    manifest = json.loads(frozen_paths(config)[1].read_text(encoding="utf-8"))
    if manifest["prompts"] != {k: j2[k] for k in manifest["prompts"]}:
        raise ValueError("the frozen retrieval was made with other J2 prompts than config.yaml dense_rag.j2")
    return cases, sha


def run_info_check(run_dir: Path, current: dict) -> None:
    """Write run_info.json on the first part; a later part with other settings is refused."""
    path = run_dir / "run_info.json"
    if path.exists():
        stored = json.loads(path.read_text(encoding="utf-8"))
        different = {k: (stored.get(k), v) for k, v in current.items() if stored.get(k) != v}
        if different:
            raise ValueError(f"{path} was made with other settings (stored, now): {different}")
    else:
        run_dir.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(current, indent=2) + "\n", encoding="utf-8")


class FinalRunner(ExperimentRunner):
    """ExperimentRunner's case loop (generate_bpmngen, run_all, resume) with the final pipeline's knowledge blocks."""

    def __init__(self, config: dict, condition: str, logger: RunLogger, output_dir: Path, generator, frozen: dict,
                 mediator=None, case_ids: list[str] | None = None):
        if condition not in CONDITIONS:
            raise ValueError(f"condition must be one of {CONDITIONS}, not {condition!r}")
        paths = config["paths"]
        self.generator_type = "bpmngen"
        self.condition = condition
        self.case_ids = case_ids or final_case_ids(config)
        self.cases_dir = project_path(config["final_run"]["cases_dir"])
        self.description_file = paths["case_description_file"]
        self.knowledge_file = paths["knowledge_block_file"]
        self.bpmn_file = paths["generated_bpmn_file"]
        self.validation_file = paths["validation_file"]
        self.output_dir = Path(output_dir)
        self.logger = logger
        self.generator = generator
        self.validator = BPMNValidator()
        self.no_knowledge_text = load_no_knowledge_text(config)
        self.frozen = frozen
        self.orchestrator = None                       # Study 1's summary hook, not used here
        self.mediator = mediator
        self.mediation_dir = self.output_dir / paths["mediation_dir"]
        self.corpus = {p.id: p for p in load_passages(project_path(config["study2_corpus"]["passages"]))}
        self.template = load_template(project_path(config["c3s"]["block_template"]))
        if condition == "C3" and mediator is None:
            raise ValueError("C3 needs the mediator (OrchestratorS)")

    def c2_block(self, case_id: str) -> str:
        passages = self.frozen[case_id]["passages"]
        return format_passages(passages) if passages else self.no_knowledge_text

    def c3_block(self, case_id: str, description: str) -> str:
        path = self.mediation_dir / f"{case_id}.json"
        if path.exists():                              # resumed after an interrupted generator call: no new model call
            return json.loads(path.read_text(encoding="utf-8"))["block"]
        passages = [self.corpus[p["passage_id"]] for p in sorted(self.frozen[case_id]["passages"],
                                                                 key=lambda p: p["rank"])]
        result = self.mediator.mediate(case_id, description, passages)
        result["block"] = build_block(result["results"], self.template)
        result["passage_ids"] = [p.id for p in passages]
        self.mediation_dir.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        return result["block"]

    def knowledge_block(self, case_id: str, description: str) -> str:
        """The only part of BPMNGen's request that differs between conditions."""
        if self.condition == "C1":
            return self.no_knowledge_text
        if case_id not in self.frozen:
            raise KeyError(f"case {case_id} is missing from the frozen retrieval file")
        return self.c2_block(case_id) if self.condition == "C2" else self.c3_block(case_id, description)


def without_knowledge(request: dict, block: str) -> str:
    """BPMNGen's request as text with the knowledge block replaced by a placeholder (it must occur once, at the end of
    the user message)."""
    # Windows writes the knowledge file with CRLF line ends (as in Study 1, for every condition); in the JSON text a
    # line end is the four characters \r\n, so compare with \n only
    text = json.dumps(request, sort_keys=True, ensure_ascii=False).replace("\\r\\n", "\\n")
    needle = json.dumps(block.strip() + "", ensure_ascii=False)[1:-1]
    if text.count(needle) != 1:
        raise GeneratorSetupError(f"the knowledge block does not occur exactly once in BPMNGen's request ({text.count(needle)}x)")
    return text.replace(needle, PLACEHOLDER)


def check_fairness(config: dict, generator, case_id: str, work_dir: Path, blocks: dict) -> dict:
    """Dry run (no API call) of the three conditions on one case: the requests must be identical except for the knowledge
    block, and each must pass the generator's own request check. Returns {condition: sha256 of the masked request}."""
    masked = {}
    for condition, block in blocks.items():
        request = generator.dry_run_request(description_path(config, case_id), block, work_dir / condition)
        generator.check_request(request)
        masked[condition] = without_knowledge(request, block)
    if len(set(masked.values())) != 1:
        raise GeneratorSetupError("BPMNGen's requests for C1, C2 and C3 differ outside the knowledge block")
    return {c: hashlib.sha256(t.encode("utf-8")).hexdigest() for c, t in masked.items()}


def openai_llm(config: dict):
    """The mediation client: config.yaml openai_llm with final_run.mediation_seed (nothing else changed)."""
    from dotenv import load_dotenv

    from src.llm.openai_llm import OpenAILLM
    load_dotenv(project_path(config["paths"]["env_file"]))
    changed = copy.deepcopy(config)
    changed["openai_llm"]["seed"] = config["final_run"]["mediation_seed"]
    return OpenAILLM.from_config(changed)


def mediation_llm(config: dict, digest: str | None = None):
    """The mediation client of the study: gpt-6-luna (final, other areas) or the Ollama model (THESIS_STUDY=gemma)."""
    from src.gemma_run import is_ollama_study, ollama_mediation_llm
    return ollama_mediation_llm(config, digest) if is_ollama_study(config) else openai_llm(config)


def next_part(log_dir: Path, condition: str, run_id: str) -> int:
    return 1 + len(list(Path(log_dir).glob(f"{condition}_{run_id}*.jsonl")))


def run_id_prefix(config: dict) -> str:
    """final_rep for the final study, other_rep for the extra study (config final_run.run_id_prefix)."""
    return config["final_run"].get("run_id_prefix", "final_rep")


def previous_repetition_complete(config: dict, repetition: int) -> bool:
    if repetition == 1:
        return True
    previous = project_path(config["final_run"]["runs_dir"]) / f"{run_id_prefix(config)}{repetition - 1}"
    return all((previous / c / case / config["paths"]["validation_file"]).exists()
               for c in CONDITIONS for case in final_case_ids(config))


def main(argv: list[str] | None = None, llm=None, generator=None, config: dict | None = None) -> list[dict] | None:
    config = config or load_config()
    parser = argparse.ArgumentParser(description="Final pipeline: one condition, one repetition (REAL RUN only).")
    parser.add_argument("--condition", choices=CONDITIONS)
    parser.add_argument("--repetition", type=int, choices=range(1, config["experiment"]["repetitions"] + 1))
    parser.add_argument("--run-id", default=None, help="default: final_run.run_id_prefix + repetition (final_rep<n>)")
    parser.add_argument("--cases", nargs="+", default=None, help="only these case ids (config order)")
    parser.add_argument("--check-only", action="store_true", help="setup checks and the three dry-run requests; no API call")
    args = parser.parse_args(argv)
    if not args.check_only and not (args.condition and args.repetition):
        parser.error("--condition and --repetition are required (or --check-only)")
    run_id = args.run_id or f"{run_id_prefix(config)}{args.repetition}"
    try:
        frozen, sha = check_setup(config)
        known = final_case_ids(config)
        if args.cases:
            unknown = [c for c in args.cases if c not in known]
            if unknown:
                raise ValueError(f"unknown case id(s) {unknown}; known: {' '.join(known)}")
        case_ids = [c for c in known if c in args.cases] if args.cases else known
        logs = project_path(config["paths"]["logs"])
        from dotenv import load_dotenv
        load_dotenv(project_path(config["paths"]["env_file"]))      # OPENAI_API_KEY for BPMNGen's process (never printed)
        from src.gemma_run import check_other_repetitions, describe_ollama, is_ollama_study, ollama_facts, \
            ollama_generator
        ollama = is_ollama_study(config)
        facts = {}
        if args.check_only:
            logger = RunLogger(logs, "CHECK", f"check_{run_id}", next_part(logs, "CHECK", f"check_{run_id}"))
        else:
            if args.run_id is None and not previous_repetition_complete(config, args.repetition):
                raise ValueError(f"repetition {args.repetition - 1} is not complete (every condition and case)")
            if ollama and generator is None:                 # the exact model file, read once (no model call)
                facts = ollama_facts(config)
                check_other_repetitions(config, facts, run_id)
            run_dir = project_path(config["final_run"]["runs_dir"]) / run_id
            run_info_check(run_dir, settings(config, sha) | facts | {"run_id": run_id, "repetition": args.repetition})
            logger = RunLogger(logs, args.condition, run_id, next_part(logs, args.condition, run_id))
        if generator is None:
            generator = (ollama_generator(config, logger, facts.get("ollama_model_digest")) if ollama
                         else BPMNGenOpenAIGenerator(config, logger))
        generator.logger = logger
        generator.check_setup()
        if args.check_only:
            case = case_ids[0]
            no_knowledge = load_no_knowledge_text(config)
            c2 = format_passages(frozen[case]["passages"]) if frozen[case]["passages"] else no_knowledge
            template = load_template(project_path(config["c3s"]["block_template"]))
            c3 = build_block([{"passage_id": "X", "label": "applies", "requirement": "The business must act.",
                               "missing": ""}], template)
            work = project_path(config["final_run"]["runs_dir"]).parent / "diagnostics" / f"final_check_{run_id}"
            fingerprints = check_fairness(config, generator, case, work, {"C1": no_knowledge, "C2": c2, "C3": c3})
            print(f"Setup OK (retrieval {sha[:12]}...). Case {case}: C1, C2 and C3 requests are identical except for "
                  f"the knowledge block; masked request SHA-256 {next(iter(fingerprints.values()))[:16]}...")
            if ollama:
                print(describe_ollama(config))
            return None
        mediator = None
        if args.condition == "C3":
            from scripts.mediation_s_run import make_orchestrator
            llm = llm or mediation_llm(config, facts.get("ollama_model_digest"))
            mediator = make_orchestrator(config, llm, logs / f"{run_id}_mediation", run_id)
    except (FileExistsError, FileNotFoundError, ValueError, RuntimeError, GeneratorSetupError, LLMUnavailableError) as e:
        sys.exit(f"Not started: {e}")
    runner = FinalRunner(config, args.condition, logger, run_dir / args.condition, generator, frozen, mediator, case_ids)
    print(f"Run {run_id} | condition {args.condition} | part {logger.part} | generator BPMNGen/{config['final_run']['generator']['model']}"
          f" | {len(case_ids)} case(s)\n")
    try:
        records = runner.run_all()
    except RunInterrupted as e:
        sys.exit(f"Run interrupted, {e}\nFinished in this part: {' '.join(runner.ran) or 'none'}. "
                 f"Run the same command again later to continue.")
    print_summary(records)
    print(f"\nOutputs: {runner.output_dir}\nLog:     {logger.log_path}")
    return records


if __name__ == "__main__":
    main()
