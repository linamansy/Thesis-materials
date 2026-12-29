"""Runner of the M2 decider comparison on FV-J (docs/prereg_c3s_m2_19nov.md, FROZEN 19 Nov 2026). It calls the
OpenAI API (gpt-6-luna and the embedding model): run it only on a "REAL RUN" instruction.

Two steps, each its own command:

  retrieval   J2 ONCE on the 38 FV-J items and the 7 plain bases, then frozen (frozen_dense_fvj_J2.json + manifest).
              Exactly the J2 of FV-I's OLD arm: scripts/dense_rag_test.make_j2_rag with config.yaml dense_rag.j2 (its
              frozen question and judge prompts, dense top 3 per question, judge keeps 0-10) and
              scripts/fvh_retrieval.run_arm. Both arms decide on this one retrieval.
  mediation   each arm (OLD, M2) decides 3 times on the same 70 processes (scripts/fvg_mediation.build_runs: the 38
              items with their set, and for the 32 judgement and trap items their plain base with the SAME set).
              The set is J2's frozen set; with Deviation 1 (decider_lists, FIX_LOG Milestone 43) the item's own
              target or trap paragraph is appended when J2 missed it, so the decider is tested on its own. Exactly the C3s of FV-I: scripts/fvh_mediation.make_mediator (C3sMediationAgent +
              C3sMediator with the five code checks) and scripts/run_mediation_c3s.run_all (block from the frozen
              template). The arms differ ONLY in the decider prompt file. Run n uses gpt-6-luna seed
              fvj_check.run_seeds[n-1] for both arms.

Before anything runs (a failed check stops with "Not started"): the prereg, key and descriptions have their frozen
SHA-256; fvj_check's J2 prompts are dense_rag.j2's; OLD's decider prompt is the frozen C3s prompt; every prompt and the
block template match their SHA-256; retrieval has not been frozen before (it runs once); mediation needs it frozen.

Outputs:
  fvj_check.retrieval_output_dir/<UTC time>/J2/<case>.json (+ J2/logs/, usage.jsonl); the frozen file in frozen_dir
  fvj_check.mediation_output_dir/<UTC time>/<arm>/run<n>/runs/<run id>.json (+ logs/); summary.json at the end
--resume <folder> continues a stopped step: processes with a saved file are not called again.

Then: scripts/fvg_overapply.py --check fvj_check --mediation <folder>/<arm> for each arm, and scripts/fvj_rules.py.

Run from the project root:
    .venv\\Scripts\\python.exe -m scripts.fvj_run retrieval [--resume <folder>]
    .venv\\Scripts\\python.exe -m scripts.fvj_run mediation [--resume <folder>]
"""

import argparse
import copy
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from scripts.fvg_mediation import build_runs
from scripts.fvh_mediation import check_prompts, make_mediator
from scripts.fvh_retrieval import run_arm
from scripts.run_mediation_c3s import run_all
from src.config import load_config, project_path
from src.retrieval.dense_rag_sets import load_frozen
from src.retrieval.embedding_cache import file_sha256
from src.retrieval.fvg_set import load_fvg

SECTION = "fvj_check"
RETRIEVAL = "J2"          # the one shared retrieval: frozen_dense_fvj_J2.json


def frozen_paths(config: dict) -> tuple[Path, Path]:
    spec = config[SECTION]
    folder = project_path(spec["frozen_dir"])
    name = f"frozen_dense_{spec['frozen_name']}_{RETRIEVAL}"
    return folder / f"{name}.json", folder / f"{name}_manifest.json"


def check_setup(config: dict):
    """Every check that needs no model call. Returns the FV-J set. Raises ValueError on any difference."""
    spec, j2 = config[SECTION], config["dense_rag"]["j2"]
    fvj = load_fvg(config, SECTION)                          # prereg, key and descriptions hashes
    for name in ("questions_prompt", "questions_prompt_sha256", "judge_prompt", "judge_prompt_sha256"):
        if spec["retrieval"][name] != j2[name]:
            raise ValueError(f"fvj_check.retrieval.{name} is not dense_rag.j2's (the frozen J2): "
                             f"{spec['retrieval'][name]} != {j2[name]}")
    if spec["arms"]["OLD"]["c3s_prompt_sha256"] != config["c3s"]["prompt_sha256"]:
        raise ValueError("arm OLD's decider prompt is not the frozen C3s prompt (config.yaml c3s.prompt_sha256)")
    if list(spec["arms"]) != ["OLD", "M2"]:
        raise ValueError(f"fvj_check.arms must be OLD and M2, found {list(spec['arms'])}")
    if len(spec["run_seeds"]) != spec["runs_per_arm"]:
        raise ValueError("fvj_check.run_seeds must have one seed per run")
    check_prompts(config, SECTION)                            # block template + both decider prompts
    return fvj


def freeze(config: dict, results: dict, folder: Path, info: dict) -> str:
    """Write the frozen retrieval and its manifest; return its SHA-256."""
    spec = config[SECTION]
    frozen_path, manifest_path = frozen_paths(config)
    frozen = {"created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
              "method": f"J2 of {spec['prereg']}; frozen by scripts/fvj_run.py",
              "case_ids": list(results),
              "cases": {cid: {"passages": [{"rank": p["rank"], "passage_id": p["passage_id"], "text": p["text"]}
                                           for p in r["passages"]]} for cid, r in results.items()}}
    frozen_path.parent.mkdir(parents=True, exist_ok=True)
    frozen_path.write_text(json.dumps(frozen, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    sha = file_sha256(frozen_path)
    manifest = {"description": "Frozen FV-J retrieval (scripts/fvj_run.py), shared by arms OLD and M2; never changed.",
                "file": str(frozen_path).replace("\\", "/"), "sha256": sha, "created_at": frozen["created_at"],
                "prompts": spec["retrieval"], "prereg": spec["prereg"], "prereg_sha256": spec["prereg_sha256"],
                "key_sha256": spec["key_sha256"], "descriptions_sha256": spec["descriptions_sha256"],
                "stages_dir": str(folder).replace("\\", "/")} | info
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return sha


def retrieval(config: dict, out_dir: Path, llm=None, embedder=None) -> dict:
    from scripts.dense_rag_test import make_j2_rag
    from src.freeze_sr import response_models
    from src.retrieval.passage import load_passages

    dense = config["dense_rag"]
    try:
        fvj = check_setup(config)
        if any(p.exists() for p in frozen_paths(config)):
            raise ValueError(f"{frozen_paths(config)[0]} exists: the FV-J retrieval runs once")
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
        rag, llm = make_j2_rag(config, passages, embedder, out_dir / RETRIEVAL, out_dir.name, llm=llm)
    except (ValueError, RuntimeError, FileNotFoundError) as e:
        sys.exit(f"Not started: {e}")
    results = run_arm(fvj.cases(), rag, out_dir / RETRIEVAL)
    info = {"model": llm.model, "response_models": response_models(out_dir / RETRIEVAL / "logs"),
            "embedding_model": dense["embedding_model"], "top_k_per_question": dense["j2"]["top_k_per_question"],
            "max_chosen": dense["j2"]["max_chosen"], "seed": config["openai_llm"]["seed"],
            "corpus_sha256": file_sha256(project_path(config["study2_corpus"]["passages"]))}
    sha = freeze(config, results, out_dir / RETRIEVAL, info)
    print(f"\nSaved in {out_dir}\nJ2 frozen, sha256 {sha}"
          f"\nthis session: model calls {getattr(llm, 'calls', None)}, tokens {getattr(llm, 'total_tokens', None)}")
    return results


def decider_lists(fvj, lists: dict, spec: dict) -> dict:
    """The paragraphs each process is decided on. Registered: J2's frozen set. Deviation 1 (FIX_LOG Milestone 43,
    fvj_check.decider_inputs = j2_plus_key_paragraph, decided before any mediation output): J2 missed 11 of 20
    targets and all 12 trap paragraphs, which would leave the decider almost nothing to be tested on. So each item
    (and its plain base) gets J2's set unchanged, then its own target or trap paragraph appended if J2 missed it.
    The decider, not retrieval, is what M2 changes."""
    if spec.get("decider_inputs", "j2") == "j2":
        return lists
    if spec["decider_inputs"] != "j2_plus_key_paragraph":
        raise ValueError(f"unknown fvj_check.decider_inputs {spec['decider_inputs']!r}")
    out = copy.deepcopy(lists)
    for iid, entry in fvj.key.items():
        have = [p["passage_id"] for p in out[iid]["passages"]]
        for pid in (entry.get("accepted_target_ids") or []) + (entry.get("trap_paragraph_ids") or []):
            if pid not in have:
                out[iid]["passages"].append({"rank": None, "passage_id": pid, "added": "key paragraph (Deviation 1)"})
    return out


def openai_for_seed(config: dict):
    """The real decider client of one run: config.yaml openai_llm with this run's seed (nothing else changed)."""
    from dotenv import load_dotenv
    from src.llm.openai_llm import OpenAILLM
    load_dotenv(project_path(config["paths"]["env_file"]))

    def make(seed: int):
        changed = copy.deepcopy(config)
        changed["openai_llm"]["seed"] = seed
        return OpenAILLM.from_config(changed)
    return make


def mediation(config: dict, out_dir: Path, llm_for_seed=None) -> dict:
    from src.mediation.c3s_block import load_template
    from src.retrieval.passage import load_passages

    spec = config[SECTION]
    try:
        fvj = check_setup(config)
        frozen_path, manifest_path = frozen_paths(config)
        if not frozen_path.exists():
            raise ValueError("retrieval not frozen yet: run scripts.fvj_run retrieval first")
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        if file_sha256(frozen_path) != manifest["sha256"]:
            raise ValueError(f"{frozen_path} differs from its manifest SHA-256")
        lists = decider_lists(fvj, load_frozen(frozen_path)[0], spec)
    except ValueError as e:
        sys.exit(f"Not started: {e}")
    corpus = {p.id: p for p in load_passages(project_path(config["study2_corpus"]["passages"]))}
    runs = build_runs(fvj, lists, corpus)
    template = load_template(project_path(config["c3s"]["block_template"]))
    llm_for_seed = llm_for_seed or openai_for_seed(config)
    outputs, usage = {}, []
    for n, seed in enumerate(spec["run_seeds"], start=1):
        llm = llm_for_seed(seed)
        for arm in spec["arms"]:
            folder = out_dir / arm / f"run{n}"
            mediator = make_mediator(config, arm, llm, folder / "logs", out_dir.name, SECTION)
            outputs[(arm, n)] = run_all(runs, mediator, template, folder)
        usage.append({"run": n, "seed": seed, "model": getattr(llm, "model", None),
                      "calls": getattr(llm, "calls", None), "tokens": getattr(llm, "total_tokens", None)})
    (out_dir / "summary.json").write_text(json.dumps(
        {"prereg": spec["prereg"], "prereg_sha256": spec["prereg_sha256"], "retrieval_sha256": manifest["sha256"],
         "arms": spec["arms"], "decider_inputs": spec.get("decider_inputs", "j2"),
         "processes_per_run": len(runs), "runs": usage}, indent=2) + "\n", encoding="utf-8")
    print(f"\nSaved in {out_dir}\n" + "\n".join(f"run {u['run']} (seed {u['seed']}): calls {u['calls']}, "
                                                f"tokens {u['tokens']}" for u in usage))
    return outputs


def main(argv: list[str] | None = None, llm=None, embedder=None, llm_for_seed=None):
    parser = argparse.ArgumentParser(description="M2 decider comparison on FV-J (REAL RUN only).")
    parser.add_argument("step", choices=["retrieval", "mediation"])
    parser.add_argument("--resume", help="an earlier output folder of the same step to continue")
    args = parser.parse_args(argv)
    config = load_config()
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    key = "retrieval_output_dir" if args.step == "retrieval" else "mediation_output_dir"
    out_dir = Path(args.resume) if args.resume else project_path(config[SECTION][key]) / stamp
    if args.step == "retrieval":
        return retrieval(config, out_dir, llm, embedder)
    return mediation(config, out_dir, llm_for_seed)


if __name__ == "__main__":
    main()
