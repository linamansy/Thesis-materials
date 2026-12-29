"""J2 retrieval for the final pipeline (FIX_LOG Milestone 51). It calls the OpenAI API (gpt-6-luna and the embedding
model): run it only on a "REAL RUN" instruction.

Exactly the J2 of every earlier test (scripts/dense_rag_test.make_j2_rag with config.yaml dense_rag.j2, whose two
prompts must have their pre-registered SHA-256): one gpt-6-luna call writes up to 2 legal issues per sentence, the top 3
paragraphs per issue are found by dense search (text-embedding-3-large), one judge call per case keeps 0-10. It runs
ONCE on the 27 descriptions of the final dataset (final_run.cases_dir, src/final_cases.py) and is then frozen:
final_run.retrieval.frozen_dir/frozen_dense_final_J2.json plus a manifest with its SHA-256, the prompt hashes and the
corpus hash. C2 and C3 only read that file (src/run_final.py); retrieval is never run inside a condition.

Outputs: final_run.retrieval.output_dir/<UTC time>/J2/<case>.json (+ logs/, usage.jsonl); the frozen file and manifest.
--resume <folder> continues a stopped run (a saved case file is not called again).

Run from the project root:
    .venv\\Scripts\\python.exe -m scripts.final_retrieval [--resume <folder>]
"""

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from scripts.fvh_retrieval import run_arm
from src.config import load_config, project_path
from src.retrieval.embedding_cache import file_sha256

NAME = "J2"


def frozen_paths(config: dict) -> tuple[Path, Path]:
    spec = config["final_run"]["retrieval"]
    stem = f"frozen_dense_{spec['frozen_name']}_{NAME}"
    folder = project_path(spec["frozen_dir"])
    return folder / f"{stem}.json", folder / f"{stem}_manifest.json"


def case_descriptions(config: dict) -> dict:
    """The 27 descriptions of the final dataset (src/final_cases.py; key and description hashes checked)."""
    from src.final_cases import case_ids, description_path
    return {cid: description_path(config, cid).read_text(encoding="utf-8") for cid in case_ids(config)}


def freeze(config: dict, results: dict, folder: Path, info: dict) -> str:
    frozen_path, manifest_path = frozen_paths(config)
    frozen = {"created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
              "method": "J2 (config dense_rag.j2) on the final dataset (final_run.cases_dir); frozen by scripts/final_retrieval.py",
              "case_ids": list(results),
              "cases": {cid: {"passages": [{"rank": p["rank"], "passage_id": p["passage_id"], "text": p["text"]}
                                           for p in r["passages"]]} for cid, r in results.items()}}
    frozen_path.parent.mkdir(parents=True, exist_ok=True)
    frozen_path.write_text(json.dumps(frozen, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    sha = file_sha256(frozen_path)
    manifest = {"description": "Frozen J2 retrieval of the final pipeline (scripts/final_retrieval.py), read by C2 and C3; "
                               "never changed.",
                "file": str(frozen_path).replace("\\", "/"), "sha256": sha, "created_at": frozen["created_at"],
                "prompts": {k: config["dense_rag"]["j2"][k] for k in
                            ("questions_prompt", "questions_prompt_sha256", "judge_prompt", "judge_prompt_sha256")},
                "stages_dir": str(folder).replace("\\", "/")} | info
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return sha


def main(argv: list[str] | None = None, llm=None, embedder=None) -> dict:
    from scripts.dense_rag_test import make_j2_rag
    from src.freeze_sr import response_models
    from src.retrieval.passage import load_passages

    parser = argparse.ArgumentParser(description="J2 retrieval for the final pipeline (REAL RUN only).")
    parser.add_argument("--resume", help="an earlier output folder to continue")
    args = parser.parse_args(argv)
    config = load_config()
    dense = config["dense_rag"]
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out_dir = Path(args.resume) if args.resume else project_path(config["final_run"]["retrieval"]["output_dir"]) / stamp
    try:
        if any(p.exists() for p in frozen_paths(config)):
            raise ValueError(f"{frozen_paths(config)[0]} exists: the final retrieval runs once")
        cases = case_descriptions(config)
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
        rag, llm = make_j2_rag(config, passages, embedder, out_dir / NAME, out_dir.name, llm=llm)
    except (ValueError, RuntimeError, FileNotFoundError) as e:
        sys.exit(f"Not started: {e}")
    results = run_arm(cases, rag, out_dir / NAME)
    info = {"model": llm.model, "response_models": response_models(out_dir / NAME / "logs"),
            "embedding_model": dense["embedding_model"], "top_k_per_question": dense["j2"]["top_k_per_question"],
            "max_chosen": dense["j2"]["max_chosen"], "seed": config["openai_llm"]["seed"],
            "corpus_sha256": file_sha256(project_path(config["study2_corpus"]["passages"]))}
    sha = freeze(config, results, out_dir / NAME, info)
    print(f"\nSaved in {out_dir}\nJ2 frozen, sha256 {sha}"
          f"\nthis session: model calls {getattr(llm, 'calls', None)}, tokens {getattr(llm, 'total_tokens', None)}")
    return results


if __name__ == "__main__":
    main()
