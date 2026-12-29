"""Mediation part of the FV-H test (docs/prereg_fvh_improved_18nov.md sections 3 and 5): C3s for each arm on that
arm's own frozen FV-H sets. OLD = the frozen C3s prompt, NEW = C3s v2 (config.yaml fvh_check.arms, SHA-256 checked);
the C3s code checks and block layout are the same for both. MEDIATION ONLY, no BPMN generation. It calls the OpenAI
API (gpt-6-luna): run it only on a "REAL RUN" instruction.

Processes per arm (55, built by scripts/fvg_mediation.build_runs without any model call): FH01-FH30 with the arm's
set (look-alikes also get every paragraph of their look-alike articles), and for FH01-FH25 the base with the SAME list.

Outputs in fvh_check.mediation_output_dir/<UTC time>/<arm>/: runs/<run id>.json, logs/; report.txt and summary.json
(M1-M3 of both arms). --resume <folder> continues a stopped run.

FV-I: --check fvi_check (arms OLD = C3s, FINAL = C3s v2).

Run from the project root:  .venv\\Scripts\\python.exe -m scripts.fvh_mediation [--resume <folder>]
"""

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from scripts.fvg_mediation import build_runs
from scripts.fvg_rules import mediation_rules
from scripts.fvh_retrieval import SECTION, arms_of, frozen_paths
from scripts.run_mediation_c3s import run_all
from src.config import load_config, project_path
from src.mediation.c3s_block import load_template
from src.mediation.c3s_checks import C3sMediator
from src.retrieval.dense_rag_sets import lf_sha256, load_frozen
from src.retrieval.fvg_set import load_fvg
from src.retrieval.passage import load_passages


def check_prompts(config: dict, section: str = SECTION) -> None:
    c3s = config["c3s"]
    if lf_sha256(project_path(c3s["block_template"])) != c3s["block_template_sha256"]:
        raise ValueError(f"{c3s['block_template']} differs from its pre-registered SHA-256")
    for arm in arms_of(config, section):
        spec = config[section]["arms"][arm]
        if lf_sha256(project_path(spec["c3s_prompt"])) != spec["c3s_prompt_sha256"]:
            raise ValueError(f"{spec['c3s_prompt']} differs from its SHA-256 {spec['c3s_prompt_sha256']}")


def make_mediator(config: dict, arm: str, llm, log_dir: Path, run_name: str, section: str = SECTION) -> C3sMediator:
    from src.agents.c3s_mediation_agent import C3sMediationAgent
    from src.logger import RunLogger
    from src.retrieval.text_processing import load_stopwords
    c3s = config["c3s"]
    agent = C3sMediationAgent(llm, RunLogger(log_dir, f"FVH_C3S_{arm}", run_name,
                                             part=1 + len(list(log_dir.glob(f"FVH_C3S_{arm}_*.jsonl")))),
                              template_path=project_path(config[section]["arms"][arm]["c3s_prompt"]))
    stopwords = load_stopwords(config["retrieval"]["stopwords_language"], project_path(config["paths"]["nltk_data"]))
    return C3sMediator(agent, stopwords, c3s["key_fact_min_share"], c3s["requirement_max_sentences"],
                       c3s["requirement_max_words"], c3s["requirement_banned_phrases"])


def main(argv: list[str] | None = None, llm=None) -> dict:
    parser = argparse.ArgumentParser(description="Each arm's C3s prompt on its own FV-H or FV-I sets (REAL RUN only).")
    parser.add_argument("--resume", help="an earlier output folder to continue")
    parser.add_argument("--check", default=SECTION, choices=["fvh_check", "fvi_check"])
    args = parser.parse_args(argv)
    config = load_config()
    section = args.check
    arms = arms_of(config, section)
    spec = config[section]
    try:
        check_prompts(config, section)
        fvh = load_fvg(config, section)
        lists = {}
        for arm in arms:
            if not frozen_paths(config, arm, section)[0].exists():
                raise ValueError(f"arm {arm} not frozen yet: run scripts.fvh_retrieval first")
            lists[arm] = load_frozen(frozen_paths(config, arm, section)[0])[0]
    except ValueError as e:
        sys.exit(f"Not started: {e}")
    corpus = {p.id: p for p in load_passages(project_path(config["study2_corpus"]["passages"]))}
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out_dir = Path(args.resume) if args.resume else project_path(spec["mediation_output_dir"]) / stamp
    if llm is None:
        from dotenv import load_dotenv
        from src.llm.openai_llm import OpenAILLM
        load_dotenv(project_path(config["paths"]["env_file"]))
        llm = OpenAILLM.from_config(config)
    template = load_template(project_path(config["c3s"]["block_template"]))
    results, lines = {}, []
    for arm in arms:
        mediator = make_mediator(config, arm, llm, out_dir / arm / "logs", out_dir.name, section)
        outputs = run_all(build_runs(fvh, lists[arm], corpus), mediator, template, out_dir / arm)
        results[arm], part = mediation_rules(fvh, outputs, spec["rules"])
        lines += [f"ARM {arm}"] + part + [""]
    lines.append(f"this session: model calls {getattr(llm, 'calls', None)}, tokens {getattr(llm, 'total_tokens', None)}")
    (out_dir / "report.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (out_dir / "summary.json").write_text(json.dumps(
        {"rules": results, "prereg": spec["prereg"], "model": getattr(llm, "model", None),
         "calls": getattr(llm, "calls", None), "tokens": getattr(llm, "total_tokens", None)}, indent=2) + "\n",
        encoding="utf-8")
    print("\n".join(lines) + f"\nSaved in {out_dir}")
    return results


if __name__ == "__main__":
    main()
