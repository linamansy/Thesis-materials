"""Can mediation say "does not apply"? (FIX_LOG Milestone 90; mediation only, no BPMN generation.)

In the final study mediation never labeled a paragraph "does not apply" (0 of 192), because retrieval had already removed
unrelated law. This test gives mediation, besides a variant's own frozen paragraphs, two paragraphs that cannot apply
because the description states the other party's status and the law's scope excludes it:

    customers stated to be private persons      -> two Late Payment Directive paragraphs (only between businesses
                                                   or with public authorities)
    the company buys from suppliers (a business) -> two consumer paragraphs (CRD withdrawal, SGD remedies: only for
                                                   consumers as buyers)

The out-of-scope paragraphs come last. Same prompts, model, seed and code checks as the final study (config.yaml as is).
With THESIS_STUDY=gemma the same test runs on the Gemma mediation (FIX_LOG M91) into rejection_test_gemma/.

    --part check       no model call: inputs and rendered prompts (default)
    --part run         REAL RUN: 9 variants x 3 repetitions -> results/diagnostics/rejection_test/rep<n>/<case>.json
    --part summary     no model call: labels of the out-of-scope paragraphs and of the targets
"""

import argparse
import json
import sys
from collections import Counter

from src.config import load_config, project_path
from src.final_cases import description_path

OUT = "results/diagnostics/rejection_test"               # THESIS_STUDY=gemma: results/diagnostics/rejection_test_gemma
REPETITIONS = (1, 2, 3)
PRIVATE_BUYERS = ("06.1", "13.1", "17.1", "19.1", "21.2", "45.1")
BUSINESS_BUYER = ("03.1", "05.1", "46.1")
OUT_OF_SCOPE = {**{c: ("LPD-Art3-1", "LPD-Art6-1") for c in PRIVATE_BUYERS},
                **{c: ("CRD-Art9-1", "SGD-Art13-1") for c in BUSINESS_BUYER}}


def inputs(config: dict):
    """{case: (description, [Passage ...], out-of-scope ids)}; refuses an out-of-scope id that retrieval already gave."""
    from scripts.applicability_s2_test import passages_for
    from src.retrieval.passage import load_passages
    from src.run_final import check_setup
    frozen, _ = check_setup(config)
    corpus = {p.id: p for p in load_passages(project_path(config["study2_corpus"]["passages"]))}
    out = {}
    for cid, extra in OUT_OF_SCOPE.items():
        own = passages_for(config, frozen, corpus, cid)
        if set(extra) & {p.id for p in own}:
            raise ValueError(f"{cid}: an out-of-scope paragraph is already among its retrieved paragraphs")
        out[cid] = (description_path(config, cid).read_text(encoding="utf-8"), own + [corpus[i] for i in extra], extra)
    return out


def part_check(config: dict) -> None:
    from scripts.mediation_s_run import make_orchestrator
    from src.retrieval.legal_question_judge import split_sentences
    orch = make_orchestrator(config, llm=None, log_dir=project_path(OUT) / "logs", run_name="check")
    for cid, (text, passages, extra) in inputs(config).items():
        prompt = orch.agent.build_prompt(split_sentences(text), passages)
        assert all(ph not in prompt for ph in ("{schema}", "{description}", "{paragraphs}"))
        print(f"{cid}: {len(passages)} paragraphs ({', '.join(extra)} added), prompt {len(prompt)} characters")


def part_run(config: dict) -> None:
    from scripts.mediation_s_run import make_orchestrator
    from src.run_final import mediation_llm
    data = inputs(config)
    llm = mediation_llm(config)                                 # gpt-6-luna, or Gemma in Ollama with THESIS_STUDY=gemma
    for rep in REPETITIONS:
        orch = make_orchestrator(config, llm, project_path(OUT) / "logs", f"rejection_rep{rep}")
        for cid, (text, passages, extra) in data.items():
            path = project_path(OUT) / f"rep{rep}" / f"{cid}.json"
            if path.exists():                                   # resume: never a second call for a finished case
                continue
            result = orch.mediate(cid, text, passages) | {"out_of_scope": list(extra)}
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            print(f"  rep{rep} {cid}: " + ", ".join(f"{r['passage_id']}={r['label']}" for r in result["results"]))


def part_summary(config: dict) -> None:
    from scripts.applicability_s2_test import targets
    t = targets(config)
    decoys, own_targets = Counter(), Counter()
    for rep in REPETITIONS:
        for cid in OUT_OF_SCOPE:
            path = project_path(OUT) / f"rep{rep}" / f"{cid}.json"
            if not path.exists():
                continue
            for r in json.loads(path.read_text(encoding="utf-8"))["results"]:
                if r["passage_id"] in OUT_OF_SCOPE[cid]:
                    decoys[r["label"]] += 1
                elif r["passage_id"] in t[cid]:
                    own_targets[r["label"]] += 1
    print(f"Out-of-scope paragraphs ({sum(decoys.values())} of 54): {dict(decoys)}")
    print(f"Targets of these variants: {dict(own_targets)}")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Rejection test of the mediation (mediation only).")
    parser.add_argument("--part", choices=("check", "run", "summary"), default="check")
    args = parser.parse_args(argv)
    global OUT
    config = load_config()
    if config["final_run"].get("study", "final") != "final":   # another study's model: its own folder, never mixed
        OUT = f"{OUT}_{config['final_run']['study']}"
    try:
        {"check": part_check, "run": part_run, "summary": part_summary}[args.part](config)
    except (ValueError, KeyError, FileNotFoundError) as e:
        sys.exit(f"Not started: {e}")


if __name__ == "__main__":
    main()
