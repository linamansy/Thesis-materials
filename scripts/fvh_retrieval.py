"""Retrieval part of the FV-H test (docs/prereg_fvh_improved_18nov.md sections 3 and 5): arms OLD and NEW ONCE on the
30 FV-H items and the 7 bases, then both frozen. It calls the OpenAI API (gpt-6-luna and the embedding model): run it
only on a "REAL RUN" instruction.

Both arms are J2 (scripts/dense_rag_test.make_j2_rag: legal questions -> dense top 3 per question -> one case judge,
0-10 chosen). The only difference is the two prompts in config.yaml fvh_check.arms (each checked against its SHA-256).
OLD = J2's frozen prompts; NEW = the improved prompts (questions: what is done differently, the role of each party;
judge: meaning over legal words, keep the specific paragraph). 2 calls per case and arm.

Before anything runs: the prereg, the FV-H key and descriptions have their frozen SHA-256 (src/retrieval/fvg_set.py),
and neither frozen file exists yet.

Written:
  fvh_check.retrieval_output_dir/<UTC time>/<arm>/<case>.json   every stage of every case (+ <arm>/logs/: every call)
  .../usage.jsonl                                               embedding API requests
  fvh_check.frozen_dir/frozen_dense_fvh_<arm>.json (+ _manifest.json with its SHA-256)
Passing --resume <folder> continues a stopped run: cases with a saved file are not called again.

FV-I (docs/prereg_fvi_final_18nov.md): --check fvi_check. Arms OLD and FINAL; FINAL has reuse_questions_from: OLD,
so it makes NO question call and NO search: its judge runs on OLD's saved questions and candidates of the same case
(LegalQuestionJudgeRag.rejudge), and only the judge prompt differs. 1 call per case for FINAL.

Run from the project root (add --check fvi_check for FV-I):  .venv\\Scripts\\python.exe -m scripts.fvh_retrieval [--resume <folder>]
"""

import argparse
import copy
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from src.config import load_config, project_path
from src.retrieval.embedding_cache import file_sha256
from src.retrieval.fvg_set import load_fvg

SECTION = "fvh_check"            # default; --check fvi_check for FV-I
ARMS = ("OLD", "NEW")           # FV-H; any section: arms_of(config, section)


def arms_of(config: dict, section: str) -> tuple:
    return tuple(config[section]["arms"])


def frozen_paths(config: dict, arm: str, section: str = SECTION) -> tuple[Path, Path]:
    folder = project_path(config[section]["frozen_dir"])
    name = config[section].get("frozen_name", "fvh")
    return folder / f"frozen_dense_{name}_{arm}.json", folder / f"frozen_dense_{name}_{arm}_manifest.json"


def arm_config(config: dict, arm: str, section: str = SECTION) -> dict:
    """A copy of the config whose dense_rag.j2 uses this arm's two prompts (all other J2 settings unchanged)."""
    spec = config[section]["arms"][arm]
    changed = copy.deepcopy(config)
    for name in ("questions", "judge"):
        changed["dense_rag"]["j2"][f"{name}_prompt"] = spec[f"{name}_prompt"]
        changed["dense_rag"]["j2"][f"{name}_prompt_sha256"] = spec[f"{name}_prompt_sha256"]
    return changed


def run_arm(cases: dict, rag, folder: Path, reuse: dict | None = None) -> dict:
    """One arm on every case (resume: a saved file is read, not rerun). Returns {case id: result}. With reuse
    ({case id: earlier result}) only the judge runs, on that result's questions and candidates."""
    folder.mkdir(parents=True, exist_ok=True)
    results = {}
    for case_id, text in cases.items():
        path = folder / f"{case_id}.json"
        if path.exists():
            results[case_id] = json.loads(path.read_text(encoding="utf-8"))
        else:
            results[case_id] = (rag.rejudge(case_id, text, reuse[case_id]) if reuse is not None
                                else rag.retrieve_case(case_id, text))
            path.write_text(json.dumps(results[case_id], indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"{folder.name:<4} {case_id:<6} "
              f"{' '.join(p['passage_id'] for p in results[case_id]['passages']) or '-'}", flush=True)
    return results


def freeze(config: dict, arm: str, results: dict, folder: Path, info: dict, section: str = SECTION) -> str:
    """Write the frozen file of one arm and its manifest; return its SHA-256."""
    frozen_path, manifest_path = frozen_paths(config, arm, section)
    frozen = {"created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
              "method": f"arm {arm} of {config[section]['prereg']}; frozen by scripts/fvh_retrieval.py",
              "case_ids": list(results),
              "cases": {cid: {"passages": [{"rank": p["rank"], "passage_id": p["passage_id"], "text": p["text"]}
                                           for p in r["passages"]]} for cid, r in results.items()}}
    frozen_path.parent.mkdir(parents=True, exist_ok=True)
    frozen_path.write_text(json.dumps(frozen, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    sha = file_sha256(frozen_path)
    spec = config[section]
    manifest = {"description": f"Frozen {section} retrieval (scripts/fvh_retrieval.py); never changed after freezing.",
                "file": str(frozen_path).replace("\\", "/"), "sha256": sha, "created_at": frozen["created_at"],
                "arm": arm, "prompts": spec["arms"][arm], "prereg": spec["prereg"],
                "prereg_sha256": spec["prereg_sha256"], "key_sha256": spec["key_sha256"],
                "descriptions_sha256": spec["descriptions_sha256"],
                "stages_dir": str(folder).replace("\\", "/")} | info
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return sha


def main(argv: list[str] | None = None, llm=None, embedder=None) -> dict:
    """llm and embedder can be fakes in tests; otherwise gpt-6-luna (config openai_llm) and the OpenAI embedder."""
    from scripts.dense_rag_test import make_j2_rag
    from src.freeze_sr import response_models
    from src.retrieval.passage import load_passages

    parser = argparse.ArgumentParser(description="Two retrieval arms on FV-H or FV-I items and bases (REAL RUN only).")
    parser.add_argument("--resume", help="an earlier output folder to continue")
    parser.add_argument("--check", default=SECTION, choices=["fvh_check", "fvi_check"])
    args = parser.parse_args(argv)
    config = load_config()
    section = args.check
    arms = arms_of(config, section)
    spec, dense = config[section], config["dense_rag"]
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out_dir = Path(args.resume) if args.resume else project_path(spec["retrieval_output_dir"]) / stamp
    try:
        for arm in arms:
            if any(p.exists() for p in frozen_paths(config, arm, section)):
                raise ValueError(f"{frozen_paths(config, arm, section)[0]} exists: each arm runs once on its set")
        fvh = load_fvg(config, section)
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
        rags = {}
        for arm in arms:
            rags[arm], llm = make_j2_rag(arm_config(config, arm, section), passages, embedder, out_dir / arm, stamp,
                                         llm=llm)
    except (ValueError, RuntimeError, FileNotFoundError) as e:
        sys.exit(f"Not started: {e}")
    results = {}
    for arm in arms:   # an arm that reuses another runs after it (the config lists it later)
        source = spec["arms"][arm].get("reuse_questions_from")
        results[arm] = run_arm(fvh.cases(), rags[arm], out_dir / arm, results[source] if source else None)
    shas = {}
    for arm in arms:
        info = {"model": llm.model, "response_models": response_models(out_dir / arm / "logs"),
                "embedding_model": dense["embedding_model"],
                "top_k_per_question": dense["j2"]["top_k_per_question"], "max_chosen": dense["j2"]["max_chosen"],
                "corpus_sha256": file_sha256(project_path(config["study2_corpus"]["passages"]))}
        info["reuse_questions_from"] = spec["arms"][arm].get("reuse_questions_from")
        shas[arm] = freeze(config, arm, results[arm], out_dir / arm, info, section)
    print(f"\nSaved in {out_dir}\n" + "\n".join(f"{arm} frozen, sha256 {sha}" for arm, sha in shas.items())
          + f"\nthis session: model calls {getattr(llm, 'calls', None)}, tokens {getattr(llm, 'total_tokens', None)}")
    return results


if __name__ == "__main__":
    main()
