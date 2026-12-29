"""Run dense RAG arm P or E ONCE on one test set and freeze the result (docs/prereg_dense_rag_16nov.md sections 2, 3
and 8 step 5). Calls the OpenAI embedding API for texts not yet cached: run it only on a "REAL RUN" instruction.

  - set: a name of config.yaml dense_rag.test_sets (fvd = main test; fvb, fvc, fv = descriptive only); loaded and
    checked by src/retrieval/dense_rag_sets.py (key and description hashes, B's frozen file and stage folder);
  - queries: the step quotes of B's stage files (dense_rag.query_mode), so B, P and E use the same steps;
  - arm E: the frozen enrichment lines (dense_rag.enrichment), checked by load_enrichment; P: none;
  - arm J (docs/prereg_dense_judge_16nov.md): dense top 20 per step + gpt-6-luna judge per step;
  - arm J2 (docs/prereg_dense_j2_17nov.md): every sentence -> legal questions (one gpt-6-luna call per case) ->
    top 3 per question -> one gpt-6-luna judge call per case (src/retrieval/legal_question_judge.py); J2 does not
    use B's steps; both J2 prompts must have their pre-registered SHA-256 (dense_rag.j2);
  - settings: exactly config.yaml dense_rag (top_k_per_query, score_threshold, max_hits, max_passages, neighbours).
    There are no command-line overrides: the pre-registered settings cannot be changed here.

Written (never overwritten; the run refuses to start if the frozen file exists):
  dense_rag.frozen_dir/frozen_dense_<set>_<arm>.json            the frozen layout of src/freeze_sr.py
                                                                ({"cases": {id: {"passages": [{rank, passage_id, text}]}}})
  dense_rag.frozen_dir/frozen_dense_<set>_<arm>_manifest.json   SHA-256, settings, model, sources and their hashes,
                                                                tokens, stages_dir
  dense_rag.test_output_dir/<UTC time>_<set>_<arm>/<id>.json    every query with its hits, the merged list, the final
                                                                set (with "hit"/"neighbour" and scores)
  .../usage.jsonl                                               one line per API request (tokens)

Run from the project root:
    .venv\\Scripts\\python.exe -m scripts.dense_rag_test --set fvd --arm P
"""

import argparse
import hashlib
import json
import sys
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv

from scripts.dense_rag_explore import settings_from
from src.config import load_config, project_path
from src.retrieval.baseline_steps import case_queries
from src.retrieval.dense_rag import DenseRag
from src.retrieval.dense_rag_sets import TestSet, load_set
from src.retrieval.embedding_cache import EmbeddingCache, file_sha256
from src.retrieval.enrichment import load_enrichment
from src.retrieval.passage import load_passages

ARMS = ("P", "E", "J", "J2")   # J: dense + judge per step; J2: legal questions + judge per case


def frozen_paths(config: dict, set_name: str, arm: str) -> tuple[Path, Path]:
    folder = project_path(config["dense_rag"]["frozen_dir"])
    return folder / f"frozen_dense_{set_name}_{arm}.json", folder / f"frozen_dense_{set_name}_{arm}_manifest.json"


def run_set(test_set: TestSet, rag: DenseRag, mode: str, stages_dir: Path) -> dict:
    """Retrieve every case of the set; write <id>.json into stages_dir; return {id: {"passages": [...]}}."""
    stages_dir.mkdir(parents=True, exist_ok=True)
    cases = {}
    for case_id in test_set.ids:
        steps = test_set.stage(case_id)["S1"]["steps"]
        if hasattr(rag, "retrieve_case"):    # arm J2: whole description, no step list
            result = rag.retrieve_case(case_id, test_set.description(case_id))
            queries = result["queries"]
        elif hasattr(rag, "retrieve_steps"):   # arm J: the judge needs the whole step, not only its quote
            result = rag.retrieve_steps(case_id, steps)
            queries = result["queries"]
        else:
            queries = case_queries(mode, test_set.description(case_id), steps)
            result = rag.retrieve(queries)
        (stages_dir / f"{case_id}.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n",
                                                    encoding="utf-8")
        cases[case_id] = {"passages": [{"rank": p["rank"], "passage_id": p["passage_id"], "text": p["text"]}
                                       for p in result["passages"]]}
        print(f"{case_id:<6}{len(queries):>3} queries  {' '.join(p['passage_id'] for p in result['passages'])}",
              flush=True)
    return cases


def manifest_of(config: dict, test_set: TestSet, arm: str, frozen_path: Path, frozen: dict, stages_dir: Path,
                settings, mode: str, cache_file: Path, embedder, enrichment_manifest: dict | None,
                judge_info: dict | None = None) -> dict:
    section = config["dense_rag"]
    set_prereg = section["test_sets"].get(test_set.name, {}).get("prereg")
    prereg = (set_prereg if arm in ("J", "J2") and set_prereg
              else "docs/prereg_dense_judge_16nov.md" if arm == "J" else "docs/prereg_dense_rag_16nov.md")
    return {"description": "Frozen dense-RAG retrieval (scripts/dense_rag_test.py); never changed after freezing.",
            "file": str(frozen_path).replace("\\", "/"), "sha256": file_sha256(frozen_path),
            "created_at": frozen["created_at"], "set": test_set.name, "role": test_set.role, "arm": arm,
            "case_ids": test_set.ids, "prereg": prereg, "judge": judge_info,
            "embedding_model": section["embedding_model"], "dimensions": section["dimensions"],
            "query_mode": mode, "settings": asdict(settings),
            "corpus_file": config["study2_corpus"]["passages"],
            "corpus_sha256": file_sha256(project_path(config["study2_corpus"]["passages"])),
            "cache_file": str(cache_file).replace("\\", "/"), "cache_sha256_after": file_sha256(cache_file),
            "api_texts": embedder.api_texts, "api_tokens": embedder.api_tokens,
            "enrichment": enrichment_manifest and {"sha256": enrichment_manifest["sha256"],
                                                   "model": enrichment_manifest["model"],
                                                   "prompt_sha256": enrichment_manifest["prompt_sha256"]},
            "baseline_frozen": str(test_set.baseline_path).replace("\\", "/"),
            "baseline_sha256": test_set.baseline_manifest["sha256"],
            "steps_from": str(test_set.stage_folder).replace("\\", "/"),
            "steps_folder_sha256": test_set.stage_folder_sha256,
            "key_sha256": test_set.key_sha256, "descriptions_sha256": test_set.descriptions_sha256,
            "stages_dir": str(stages_dir).replace("\\", "/")}


def make_judge_rag(config: dict, passages, embedder, stages_dir: Path, stamp: str, llm=None):
    """Arm J: DenseJudgeRag with the judge agent on config.yaml openai_llm (gpt-6-luna). Raises ValueError if the
    judge prompt differs from the pre-registered SHA-256 (after CRLF -> LF). Returns (rag, the agent's LLM)."""
    from src.agents.dense_judge_agent import DenseJudgeAgent
    from src.llm.openai_llm import OpenAILLM
    from src.logger import RunLogger
    from src.retrieval.dense_judge import DenseJudgeRag
    from src.retrieval.dense_rag_sets import lf_sha256

    spec = config["dense_rag"]["judge"]
    prompt = project_path(spec["prompt"])
    if lf_sha256(prompt) != spec["prompt_sha256"]:
        raise ValueError(f"judge prompt {prompt} differs from the pre-registered SHA-256 {spec['prompt_sha256']}")
    llm = llm or OpenAILLM.from_config(config)
    agent = DenseJudgeAgent(llm, RunLogger(stages_dir / "logs", "DENSE_JUDGE", stamp), template_path=prompt)
    return DenseJudgeRag(passages, embedder, agent, spec["candidates_per_step"], spec["max_passages"]), llm


def make_j2_rag(config: dict, passages, embedder, stages_dir: Path, stamp: str, llm=None):
    """Arm J2: LegalQuestionJudgeRag with both agents on config.yaml openai_llm (gpt-6-luna). Raises ValueError if a
    J2 prompt differs from its pre-registered SHA-256 (after CRLF -> LF). Returns (rag, the agents' shared LLM)."""
    from src.agents.case_judge_agent import CaseJudgeAgent
    from src.agents.legal_question_agent import LegalQuestionAgent
    from src.llm.openai_llm import OpenAILLM
    from src.logger import RunLogger
    from src.retrieval.dense_rag_sets import lf_sha256
    from src.retrieval.legal_question_judge import LegalQuestionJudgeRag

    spec = config["dense_rag"]["j2"]
    prompts = {}
    for name in ("questions", "judge"):
        path = project_path(spec[f"{name}_prompt"])
        if lf_sha256(path) != spec[f"{name}_prompt_sha256"]:
            raise ValueError(f"J2 {name} prompt {path} differs from the pre-registered SHA-256 "
                             f"{spec[f'{name}_prompt_sha256']}")
        prompts[name] = path
    llm = llm or OpenAILLM.from_config(config)
    logger = RunLogger(stages_dir / "logs", "DENSE_J2", stamp)
    questions = LegalQuestionAgent(llm, logger, template_path=prompts["questions"])
    judge = CaseJudgeAgent(llm, logger, template_path=prompts["judge"])
    return LegalQuestionJudgeRag(passages, embedder, questions, judge, spec["top_k_per_question"]), llm


def main(argv: list[str] | None = None) -> None:
    from src.retrieval.openai_embedder import OpenAIEmbedder

    parser = argparse.ArgumentParser(description="Run dense RAG (arm P, E or J) once on a test set and freeze it.")
    parser.add_argument("--set", required=True)
    parser.add_argument("--arm", required=True, choices=ARMS)
    args = parser.parse_args(argv)
    config = load_config()
    section = config["dense_rag"]
    frozen_path, manifest_path = frozen_paths(config, args.set, args.arm)
    try:
        if args.set not in section["test_sets"]:
            raise ValueError(f"unknown set {args.set}; sets: {list(section['test_sets'])}")
        if frozen_path.exists() or manifest_path.exists():
            raise ValueError(f"{frozen_path} exists: each arm runs once per set")
        test_set = load_set(config, args.set)
        passages = load_passages(project_path(config["study2_corpus"]["passages"]))
        enrichment, enrichment_manifest = None, None
        if args.arm == "E":
            spec = section["enrichment"]
            enrichment = load_enrichment(project_path(spec["lines_file"]), project_path(spec["manifest"]), passages)
            enrichment_manifest = json.loads(project_path(spec["manifest"]).read_text(encoding="utf-8"))
        settings, mode = settings_from(config)
        load_dotenv(project_path(config["paths"]["env_file"]))
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        stages_dir = project_path(section["test_output_dir"]) / f"{stamp}_{args.set}_{args.arm}"
        model = section["embedding_model"]
        cache_file = project_path(section["cache_dir"]) / f"{model}_{section['dimensions'] or 'full'}.jsonl"
        embedder = OpenAIEmbedder(model, EmbeddingCache(cache_file, model), section["batch_size"],
                                  section["dimensions"], usage_log=stages_dir / "usage.jsonl")
    except (ValueError, RuntimeError, FileNotFoundError) as e:
        sys.exit(f"Not started: {e}")
    judge_llm = None
    if args.arm == "J":
        rag, judge_llm = make_judge_rag(config, passages, embedder, stages_dir, stamp)
    elif args.arm == "J2":
        try:
            rag, judge_llm = make_j2_rag(config, passages, embedder, stages_dir, stamp)
        except ValueError as e:
            sys.exit(f"Not started: {e}")
    else:
        rag = DenseRag(passages, embedder, settings, enrichment)
    cases = run_set(test_set, rag, mode, stages_dir)
    frozen = {"created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
              "method": f"dense RAG arm {args.arm}, src/retrieval/dense_rag.py, config.yaml dense_rag; "
                        f"frozen by scripts/dense_rag_test.py", "case_ids": test_set.ids, "cases": cases}
    frozen_path.parent.mkdir(parents=True, exist_ok=True)
    frozen_path.write_text(json.dumps(frozen, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    judge_info = None
    if judge_llm is not None:
        from src.freeze_sr import response_models
        judge_info = {"model": judge_llm.model, "response_models": response_models(stages_dir / "logs"),
                      "calls": judge_llm.calls, "total_tokens": judge_llm.total_tokens}
        if args.arm == "J":
            judge_info.update({"prompt_file": section["judge"]["prompt"],
                               "prompt_sha256": section["judge"]["prompt_sha256"],
                               "candidates_per_step": section["judge"]["candidates_per_step"],
                               "max_passages": section["judge"]["max_passages"]})
        else:
            j2 = section["j2"]
            judge_info.update({k: j2[k] for k in ("questions_prompt", "questions_prompt_sha256", "judge_prompt",
                                                  "judge_prompt_sha256", "top_k_per_question", "max_chosen")})
    manifest = manifest_of(config, test_set, args.arm, frozen_path, frozen, stages_dir, settings, mode, cache_file,
                           embedder, enrichment_manifest, judge_info)
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"\nSaved {frozen_path}\nsha256 {hashlib.sha256(frozen_path.read_bytes()).hexdigest()}\n"
          f"API: {embedder.api_texts} texts, {embedder.api_tokens} tokens")


if __name__ == "__main__":
    main()
