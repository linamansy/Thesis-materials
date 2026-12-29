"""Development check of the applicability fix (prompts/applicability_prompt_s2.txt; FIX_LOG Milestone 89).

The frozen prompt and the final study are not touched: the fix is put into a COPY of config.yaml in memory.

    --part check       no model call: the s2 prompt is rendered for case 45 and the setup checks run (default)
    --part mediation   REAL RUN: mediation only (no BPMN) on the 14 variants, repetitions 1-3
                       -> results/diagnostics/applicability_s2/rep<n>/<case>.json
    --part generate    REAL RUN: C3 on base 45 with the s2 prompt, repetitions 1-3, run ids smoke_s2_rep<n>
                       (smoke runs: never part of any summary). Then the legal-task classifier:
                       python -m scripts.final_legal_tasks --runs smoke_s2_rep1 smoke_s2_rep2 smoke_s2_rep3
    --part summary     no model call: the numbers of the pass rule (Milestone 89)

    .venv\\Scripts\\python.exe -m scripts.applicability_s2_test --part check
"""

import argparse
import copy
import json
import sys

from src.config import load_config, project_path
from src.final_cases import description_path, load_key
from src.retrieval.dense_rag_sets import lf_sha256

S2_PROMPT = "prompts/applicability_prompt_s2.txt"
BASE = "45"
RUN_PREFIX = "smoke_s2_rep"
OUT = "results/diagnostics/applicability_s2"
REPETITIONS = (1, 2, 3)


def s2_config() -> dict:
    """config.yaml with only the applicability prompt (and its SHA-256) replaced."""
    config = copy.deepcopy(load_config())
    config["mediation_s"]["applicability_prompt"] = S2_PROMPT
    config["mediation_s"]["applicability_prompt_sha256"] = lf_sha256(project_path(S2_PROMPT))
    return config


def targets(config: dict) -> dict:
    key = load_key(config)
    out = {}
    for cid in key["case_ids"]:
        path = project_path(config["final_run"]["cases_dir"]) / cid / "variant.json"
        if path.exists():
            k = json.loads(path.read_text(encoding="utf-8"))
            out[cid] = set(k.get("accepted_target_ids") or [k["target_passage_id"]])
    return out


def passages_for(config: dict, frozen: dict, corpus: dict, cid: str) -> list:
    return [corpus[p["passage_id"]] for p in sorted(frozen[cid]["passages"], key=lambda p: p["rank"])]


def part_check(config: dict) -> None:
    from scripts.mediation_s_run import make_orchestrator
    from src.retrieval.passage import load_passages
    from src.run_final import check_setup
    frozen, sha = check_setup(config)
    corpus = {p.id: p for p in load_passages(project_path(config["study2_corpus"]["passages"]))}
    log_dir = project_path(OUT) / "check_logs"
    orch = make_orchestrator(config, llm=None, log_dir=log_dir, run_name="check")
    from src.retrieval.legal_question_judge import split_sentences
    text = description_path(config, BASE).read_text(encoding="utf-8")
    prompt = orch.agent.build_prompt(split_sentences(text), passages_for(config, frozen, corpus, BASE))
    assert all(ph not in prompt for ph in ("{schema}", "{description}", "{paragraphs}")), "a placeholder was not filled"
    assert "counts only when a sentence states it" in prompt, "the s2 rule is not in the prompt"
    print(f"Setup OK (retrieval {sha[:12]}..., s2 prompt {config['mediation_s']['applicability_prompt_sha256'][:12]}...)")
    print(f"Case {BASE}: {len(frozen[BASE]['passages'])} paragraphs, prompt {len(prompt)} characters, all placeholders filled.")
    print(f"Variants with a target: {len(targets(config))}")


def part_mediation(config: dict) -> None:
    from scripts.mediation_s_run import make_orchestrator
    from src.mediation.c3s_block import build_block, load_template
    from src.retrieval.passage import load_passages
    from src.run_final import check_setup, openai_llm
    frozen, _ = check_setup(config)
    corpus = {p.id: p for p in load_passages(project_path(config["study2_corpus"]["passages"]))}
    template = load_template(project_path(config["c3s"]["block_template"]))
    llm = openai_llm(config)
    for rep in REPETITIONS:
        orch = make_orchestrator(config, llm, project_path(OUT) / "logs", f"s2_rep{rep}")
        for cid in targets(config):
            path = project_path(OUT) / f"rep{rep}" / f"{cid}.json"
            if path.exists():                                   # resume: never a second call for a finished case
                continue
            passages = passages_for(config, frozen, corpus, cid)
            if not passages:
                continue
            result = orch.mediate(cid, description_path(config, cid).read_text(encoding="utf-8"), passages)
            result["block"] = build_block(result["results"], template)
            result["prompt_sha256"] = config["mediation_s"]["applicability_prompt_sha256"]
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            print(f"  rep{rep} {cid}: " + ", ".join(f"{r['passage_id']}={r['label']}" for r in result["results"]))


def part_generate(config: dict) -> None:
    from src.run_final import main as run_final
    for rep in REPETITIONS:
        run_final(["--condition", "C3", "--repetition", str(rep), "--run-id", f"{RUN_PREFIX}{rep}", "--cases", BASE],
                  config=config)


def part_summary(config: dict) -> None:
    from scripts.final_legal_tasks import classifier_dir
    runs = project_path(config["final_run"]["runs_dir"])
    labels, tasks = [], []
    for rep in REPETITIONS:
        med = runs / f"{RUN_PREFIX}{rep}" / "C3" / config["paths"]["mediation_dir"] / f"{BASE}.json"
        if med.exists():
            labels += [r["label"] for r in json.loads(med.read_text(encoding="utf-8"))["results"]]
        legal = classifier_dir(config) / f"{RUN_PREFIX}{rep}.json"
        if legal.exists():
            tasks += json.loads(legal.read_text(encoding="utf-8"))["records"].get(f"C3/{BASE}", {}).get("legal_tasks", [])
    in_block = sum(lab in ("applies", "may apply") for lab in labels)
    print(f"(a) base {BASE}: labels in the block {in_block} of {len(labels)} (pass: at most 3 of 12); "
          f"legal tasks {len(tasks)} (pass: fewer than 4)")
    t = targets(config)
    applies = dropped = total = 0
    for rep in REPETITIONS:
        for cid, ids in t.items():
            path = project_path(OUT) / f"rep{rep}" / f"{cid}.json"
            if not path.exists():
                continue
            for r in json.loads(path.read_text(encoding="utf-8"))["results"]:
                if r["passage_id"] in ids:
                    total += 1
                    applies += r["label"] == "applies"
                    dropped += r["label"] == "does not apply"
    print(f"(b) variant targets: applies {applies} of {total} (pass: at least 36 of 51); "
          f"does not apply {dropped} (pass: at most 2)")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Development check of applicability prompt s2.")
    parser.add_argument("--part", choices=("check", "mediation", "generate", "summary"), default="check")
    args = parser.parse_args(argv)
    config = s2_config()
    try:
        {"check": part_check, "mediation": part_mediation, "generate": part_generate,
         "summary": part_summary}[args.part](config)
    except (ValueError, KeyError, FileNotFoundError) as e:
        sys.exit(f"Not started: {e}")


if __name__ == "__main__":
    main()
