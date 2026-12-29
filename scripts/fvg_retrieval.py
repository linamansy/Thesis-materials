"""Retrieval part of the combined FV-G check (docs/prereg_fvg_combined_18nov.md sections 3 and 7 step 3): J2 and J3
ONCE on the 30 FV-G items and the 7 bases, then both frozen. It calls the OpenAI API (gpt-6-luna and the embedding
model): run it only on a "REAL RUN" instruction.

  J2  exactly as frozen in docs/prereg_dense_j2_17nov.md (scripts/dense_rag_test.make_j2_rag: same prompts, checked
      against their SHA-256, top 3 per legal question, case judge 0-10). 2 calls per case.
  J3  J2's saved result of the same case + the per-sentence judge (src/retrieval/sentence_judge.py, prompt
      fvg_check.j3, checked against its SHA-256). 1 call per case.
Before anything runs: the prereg, the FV-G key and descriptions have their frozen SHA-256 (src/retrieval/fvg_set.py),
and neither frozen file exists yet.

Written:
  fvg_check.retrieval_output_dir/<UTC time>/J2/<case>.json, J3/<case>.json   every stage of every case
  .../logs/                                                                   every model call (RunLogger)
  .../usage.jsonl                                                             embedding API requests
  fvg_check.frozen_dir/frozen_dense_fvg_J2.json and _J3.json (+ _manifest.json with their SHA-256)
     {"cases": {case id: {"passages": [{rank, passage_id, text}]}}} for FG01-FG30 and B1-B7
Passing --resume <folder> continues a stopped run: cases with a saved J2 / J3 file are not called again.

Run from the project root:  .venv\\Scripts\\python.exe -m scripts.fvg_retrieval [--resume <folder>]
"""

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from src.config import load_config, project_path
from src.retrieval.dense_rag_sets import lf_sha256
from src.retrieval.embedding_cache import file_sha256
from src.retrieval.fvg_set import load_fvg
from src.retrieval.sentence_judge import judge_case

ARMS = ("J2", "J3")


def frozen_paths(config: dict, arm: str) -> tuple[Path, Path]:
    folder = project_path(config["fvg_check"]["frozen_dir"])
    return folder / f"frozen_dense_fvg_{arm}.json", folder / f"frozen_dense_fvg_{arm}_manifest.json"


def make_j3_agent(config: dict, llm, logger):
    """J3's judge on the same LLM as J2. Raises ValueError if its prompt differs from the frozen SHA-256."""
    from src.agents.sentence_judge_agent import SentenceJudgeAgent
    spec = config["fvg_check"]["j3"]
    path = project_path(spec["judge_prompt"])
    if lf_sha256(path) != spec["judge_prompt_sha256"]:
        raise ValueError(f"J3 judge prompt {path} differs from the frozen SHA-256 {spec['judge_prompt_sha256']}")
    return SentenceJudgeAgent(llm, logger, template_path=path)


def run_cases(cases: dict, j2_rag, j3_agent, max_chosen: int, out_dir: Path) -> dict:
    """J2 then J3 for every case (resume: a saved file is read, not rerun). Returns {arm: {case id: result}}."""
    results = {arm: {} for arm in ARMS}
    for arm in ARMS:
        (out_dir / arm).mkdir(parents=True, exist_ok=True)
    for case_id, text in cases.items():
        paths = {arm: out_dir / arm / f"{case_id}.json" for arm in ARMS}
        if paths["J2"].exists():
            j2 = json.loads(paths["J2"].read_text(encoding="utf-8"))
        else:
            j2 = j2_rag.retrieve_case(case_id, text)
            paths["J2"].write_text(json.dumps(j2, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        if paths["J3"].exists():
            j3 = json.loads(paths["J3"].read_text(encoding="utf-8"))
        else:
            j3 = judge_case(case_id, j2, j3_agent, j2_rag, max_chosen)
            paths["J3"].write_text(json.dumps(j3, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        results["J2"][case_id], results["J3"][case_id] = j2, j3
        print(f"{case_id:<6} J2 {' '.join(p['passage_id'] for p in j2['passages']) or '-'}\n"
              f"{'':<6} J3 {' '.join(p['passage_id'] for p in j3['passages']) or '-'}", flush=True)
    return results


def freeze(config: dict, arm: str, results: dict, out_dir: Path, info: dict) -> str:
    """Write the frozen file of one arm and its manifest; return its SHA-256."""
    frozen_path, manifest_path = frozen_paths(config, arm)
    frozen = {"created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
              "method": f"arm {arm} of docs/prereg_fvg_combined_18nov.md; frozen by scripts/fvg_retrieval.py",
              "case_ids": list(results),
              "cases": {cid: {"passages": [{"rank": p["rank"], "passage_id": p["passage_id"], "text": p["text"]}
                                           for p in r["passages"]]} for cid, r in results.items()}}
    frozen_path.parent.mkdir(parents=True, exist_ok=True)
    frozen_path.write_text(json.dumps(frozen, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    sha = file_sha256(frozen_path)
    spec = config["fvg_check"]
    manifest = {"description": "Frozen FV-G retrieval (scripts/fvg_retrieval.py); never changed after freezing.",
                "file": str(frozen_path).replace("\\", "/"), "sha256": sha, "created_at": frozen["created_at"],
                "arm": arm, "prereg": spec["prereg"], "prereg_sha256": spec["prereg_sha256"],
                "key_sha256": spec["key_sha256"], "descriptions_sha256": spec["descriptions_sha256"],
                "stages_dir": str(out_dir / arm).replace("\\", "/")} | info
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return sha


def main(argv: list[str] | None = None, llm=None, embedder=None) -> dict:
    """llm and embedder can be fakes in tests; otherwise gpt-6-luna (config openai_llm) and the OpenAI embedder."""
    from scripts.dense_rag_test import make_j2_rag
    from src.logger import RunLogger
    from src.retrieval.passage import load_passages

    parser = argparse.ArgumentParser(description="J2 and J3 on FV-G items and bases (REAL RUN only).")
    parser.add_argument("--resume", help="an earlier output folder to continue")
    args = parser.parse_args(argv)
    config = load_config()
    spec, dense = config["fvg_check"], config["dense_rag"]
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out_dir = Path(args.resume) if args.resume else project_path(spec["retrieval_output_dir"]) / stamp
    try:
        for arm in ARMS:
            if any(p.exists() for p in frozen_paths(config, arm)):
                raise ValueError(f"{frozen_paths(config, arm)[0]} exists: each arm runs once on FV-G")
        fvg = load_fvg(config)
        passages = load_passages(project_path(config["study2_corpus"]["passages"]))
        if llm is None or embedder is None:
            from dotenv import load_dotenv
            load_dotenv(project_path(config["paths"]["env_file"]))
        if embedder is None:
            from src.retrieval.embedding_cache import EmbeddingCache
            from src.retrieval.openai_embedder import OpenAIEmbedder
            model = dense["embedding_model"]
            cache_file = project_path(dense["cache_dir"]) / f"{model}_{dense['dimensions'] or 'full'}.jsonl"
            embedder = OpenAIEmbedder(model, EmbeddingCache(cache_file, model), dense["batch_size"],
                                      dense["dimensions"], usage_log=out_dir / "usage.jsonl")
        j2_rag, llm = make_j2_rag(config, passages, embedder, out_dir, stamp, llm=llm)
        log_dir = out_dir / "logs"
        j3_agent = make_j3_agent(config, llm, RunLogger(log_dir, "FVG_J3", stamp,
                                                        part=1 + len(list(log_dir.glob("FVG_J3_*.jsonl")))))
    except (ValueError, RuntimeError, FileNotFoundError) as e:
        sys.exit(f"Not started: {e}")
    results = run_cases(fvg.cases(), j2_rag, j3_agent, spec["j3"]["max_chosen"], out_dir)
    from src.freeze_sr import response_models
    info = {"model": llm.model, "response_models": response_models(log_dir),
            "calls_this_session": getattr(llm, "calls", None), "tokens_this_session": getattr(llm, "total_tokens", None),
            "embedding_model": dense["embedding_model"],
            "j2": {k: dense["j2"][k] for k in ("questions_prompt", "questions_prompt_sha256", "judge_prompt",
                                               "judge_prompt_sha256", "top_k_per_question", "max_chosen")},
            "j3": spec["j3"], "corpus_sha256": file_sha256(project_path(config["study2_corpus"]["passages"]))}
    shas = {arm: freeze(config, arm, results[arm], out_dir, info) for arm in ARMS}
    print(f"\nSaved in {out_dir}\n" + "\n".join(f"{arm} frozen, sha256 {sha}" for arm, sha in shas.items()))
    return results


if __name__ == "__main__":
    main()
