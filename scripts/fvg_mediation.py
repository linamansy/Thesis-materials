"""Mediation part of the combined FV-G check (docs/prereg_fvg_combined_18nov.md sections 3 and 7 step 4): C3s,
exactly as frozen in docs/prereg_mediation_simple_18nov.md, on the chosen retrieval arm's FV-G sets. MEDIATION ONLY,
no BPMN generation. It calls the OpenAI API (gpt-6-luna): run it only on a "REAL RUN" instruction.

Which sets: scripts/fvg_rules.retrieval_rules on the frozen J2 and J3 files (the arm that passes; both pass -> J3 only
if it finds more and makes no more look-alike mistakes; neither -> J2's sets, and the mediation is a report only).

Processes (55, built without any model call):
  items   FG01-FG30, each with its frozen set; the look-alikes FG21-FG25 also get every paragraph of their
          look-alike articles (key decoy_articles), after the set
  bases   for each target item (FG01-FG20) and look-alike (FG21-FG25): its base process (no added sentence) with the
          SAME list as its item
Before anything runs: the C3s prompt and block layout have their pre-registered SHA-256, FV-G has its frozen hashes,
both retrieval arms are frozen and match their manifests.

Outputs in fvg_check.mediation_output_dir/<UTC time>/: runs/<run id>.json (every result + the knowledge block),
logs/ (every model call), report.txt (M1-M3), summary.json. --resume <folder> continues a stopped run.

Run from the project root:  .venv\\Scripts\\python.exe -m scripts.fvg_mediation [--resume <folder>]
"""

import argparse
import collections
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from scripts.fvg_rules import load_arms, mediation_rules, retrieval_rules
from scripts.run_mediation_c3s import run_all
from src.config import load_config, project_path
from src.mediation.c3s_block import load_template
from src.mediation.c3s_checks import C3sMediator
from src.rag_v3_steps import article_id_of
from src.retrieval.dense_rag_sets import lf_sha256
from src.retrieval.fvg_set import FvgSet, load_fvg
from src.retrieval.passage import load_passages


def check_c3s(config: dict) -> None:
    spec = config["c3s"]
    for name in ("prompt", "block_template"):
        if lf_sha256(project_path(spec[name])) != spec[f"{name}_sha256"]:
            raise ValueError(f"{spec[name]} differs from its pre-registered SHA-256 {spec[f'{name}_sha256']}")


def build_runs(fvg: FvgSet, lists: dict, corpus: dict) -> list[dict]:
    """The 55 processes: run id, role, item, description, passages (corpus objects)."""
    by_article = collections.defaultdict(list)
    for pid in corpus:
        by_article[article_id_of(pid)].append(pid)
    runs = []
    for role in ("item", "base"):
        for iid, entry in fvg.key.items():
            # FV-G to FV-I name the item type "shape", FV-J (frozen key) names it "kind"; neutral items get no base run
            if role == "base" and entry.get("shape", entry.get("kind")) == "neutral":
                continue
            ids = [p["passage_id"] for p in lists[iid]["passages"]]
            for decoy in entry.get("decoy_articles") or []:
                ids += [pid for pid in by_article[decoy] if pid not in ids]
            text = fvg.items[iid] if role == "item" else fvg.bases[fvg.base_of(iid)]
            runs.append({"run_id": f"fvg_{role}_{iid}", "role": role, "item": iid, "description": text,
                         "passages": [corpus[i] for i in ids]})
    return runs


def main(argv: list[str] | None = None, llm=None) -> dict:
    parser = argparse.ArgumentParser(description="C3s on the chosen FV-G sets (REAL RUN only).")
    parser.add_argument("--resume", help="an earlier output folder to continue")
    args = parser.parse_args(argv)
    config = load_config()
    spec, c3s = config["fvg_check"], config["c3s"]
    try:
        check_c3s(config)
        fvg = load_fvg(config)
        arms = load_arms(config)
        if set(arms) != {"J2", "J3"}:
            raise ValueError(f"retrieval not frozen yet (found {sorted(arms)}): run scripts.fvg_retrieval first")
    except ValueError as e:
        sys.exit(f"Not started: {e}")
    retrieval, _ = retrieval_rules(fvg, arms, spec["rules"])
    arm = retrieval["mediation_lists"]
    corpus = {p.id: p for p in load_passages(project_path(config["study2_corpus"]["passages"]))}
    runs = build_runs(fvg, arms[arm], corpus)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out_dir = Path(args.resume) if args.resume else project_path(spec["mediation_output_dir"]) / stamp
    from src.agents.c3s_mediation_agent import C3sMediationAgent
    from src.logger import RunLogger
    from src.retrieval.text_processing import load_stopwords
    if llm is None:
        from dotenv import load_dotenv
        from src.llm.openai_llm import OpenAILLM
        load_dotenv(project_path(config["paths"]["env_file"]))
        llm = OpenAILLM.from_config(config)
    log_dir = out_dir / "logs"
    agent = C3sMediationAgent(llm, RunLogger(log_dir, "FVG_C3S", out_dir.name,
                                             part=1 + len(list(log_dir.glob("FVG_C3S_*.jsonl")))),
                              template_path=project_path(c3s["prompt"]))
    stopwords = load_stopwords(config["retrieval"]["stopwords_language"], project_path(config["paths"]["nltk_data"]))
    mediator = C3sMediator(agent, stopwords, c3s["key_fact_min_share"], c3s["requirement_max_sentences"],
                           c3s["requirement_max_words"], c3s["requirement_banned_phrases"])
    print(f"Sets: {arm} ({'retrieval confirmed' if retrieval['confirmed'] else 'retrieval NOT confirmed: report only'})")
    outputs = run_all(runs, mediator, load_template(project_path(c3s["block_template"])), out_dir)
    result, lines = mediation_rules(fvg, outputs, spec["rules"])
    lines = [f"Sets: {arm}; retrieval confirmed: {retrieval['confirmed']}"] + lines
    lines.append(f"  this session: model calls {getattr(llm, 'calls', None)}, tokens {getattr(llm, 'total_tokens', None)}")
    (out_dir / "report.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (out_dir / "summary.json").write_text(json.dumps(
        {"rules": result, "lists_arm": arm, "retrieval_confirmed": retrieval["confirmed"], "prereg": spec["prereg"],
         "model": getattr(llm, "model", None), "calls": getattr(llm, "calls", None),
         "tokens": getattr(llm, "total_tokens", None)}, indent=2) + "\n", encoding="utf-8")
    print("\n".join(lines) + f"\nSaved in {out_dir}")
    return result


if __name__ == "__main__":
    main()
