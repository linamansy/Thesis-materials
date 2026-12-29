"""Data audit of the final dataset (docs/prereg_data_audit_20nov.md, FROZEN 20 Nov 2026). No generator.

  mediation   OrchestratorS (ApplicabilityAgentS -> RequirementAgentS, the five code checks, word limit
              mediation_s.requirement_max_words) on each of the 27 descriptions of data/final_cases with ITS frozen J2
              set (scripts/final_retrieval.py must have run). gpt-6-luna, seed final_run.mediation_seed, one run.
              It calls the OpenAI API: run it only on a "REAL RUN" instruction.
  rules       no model call: A1 (variants: an accepted id found AND "applies" in >= a1_min of 14) and A2 (bases: no
              accepted id of that base's variants "applies"), plus a review sheet for Lina (review.md).

Before anything runs: the prereg, the dataset key and every description, and the frozen J2 file have their SHA-256
(run_final.check_setup, the same checks as the real run).
Output: final_run.audit.output_dir/<UTC time>/runs/<case>.json (+ logs/), summary.json; rules: report.txt, result.json,
review.md in that folder. --resume <folder> continues a stopped mediation.

Run from the project root:
    .venv\\Scripts\\python.exe -m scripts.final_audit mediation [--resume <folder>]
    .venv\\Scripts\\python.exe -m scripts.final_audit rules --mediation <folder>
"""

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from src.config import load_config, project_path
from src.final_cases import description_path, load_key
from src.retrieval.dense_rag_sets import lf_sha256

APPLIES, MAY_APPLY, NOT_APPLY = "applies", "may apply", "does not apply"


def check_prereg(config: dict) -> None:
    spec = config["final_run"]["audit"]
    if lf_sha256(project_path(spec["prereg"])) != spec["prereg_sha256"]:
        raise ValueError(f"{spec['prereg']} differs from its frozen SHA-256 {spec['prereg_sha256']}")


def mediation(config: dict, out_dir: Path, llm=None) -> dict:
    from scripts.mediation_s_run import make_orchestrator
    from scripts.run_mediation_c3s import run_all
    from src.mediation.c3s_block import load_template
    from src.retrieval.passage import load_passages
    from src.run_final import check_setup, openai_llm

    try:
        check_prereg(config)
        frozen, retrieval_sha = check_setup(config)
        key = load_key(config)
    except ValueError as e:
        sys.exit(f"Not started: {e}")
    corpus = {p.id: p for p in load_passages(project_path(config["study2_corpus"]["passages"]))}
    runs = [{"run_id": cid, "description": description_path(config, cid).read_text(encoding="utf-8"),
             "passages": [corpus[p["passage_id"]] for p in sorted(frozen[cid]["passages"], key=lambda p: p["rank"])]}
            for cid in key["case_ids"]]
    llm = llm or openai_llm(config)
    orchestrator = make_orchestrator(config, llm, out_dir / "logs", out_dir.name)
    outputs = run_all(runs, orchestrator, load_template(project_path(config["c3s"]["block_template"])), out_dir)
    summary = {"prereg": config["final_run"]["audit"]["prereg"], "retrieval_sha256": retrieval_sha,
               "key_sha256": config["final_run"]["key_sha256"], "seed": config["final_run"]["mediation_seed"],
               "model": getattr(llm, "model", None), "calls": getattr(llm, "calls", None),
               "tokens": getattr(llm, "total_tokens", None), "cases": len(runs),
               "answer_failed": sorted(k for k, o in outputs.items() if o["answer_failed"])}
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(f"\nSaved in {out_dir}\ncalls {summary['calls']}, tokens {summary['tokens']}")
    return outputs


def label_of(output: dict, ids) -> str | None:
    """The best final label among ids (applies > may apply > does not apply); None if none of them was retrieved."""
    labels = [r["label"] for r in output["results"] if r["passage_id"] in ids]
    return next((x for x in (APPLIES, MAY_APPLY, NOT_APPLY) if x in labels), None)


def evaluate(key: dict, outputs: dict) -> dict:
    variants = {c: i for c, i in key["items"].items() if i["kind"] == "variant"}
    per_variant = {}
    for cid, item in variants.items():
        label = label_of(outputs[cid], item["accepted_target_ids"])
        found = label is not None
        per_variant[cid] = {"found": found, "label": label, "ok": found and label == APPLIES,
                            "group": item["group"], "target": item["target_passage_id"],
                            "step": ("ok" if label == APPLIES else "not found" if not found
                                     else f"found but {label}")}
    base_hits = {}
    for base in [c for c, i in key["items"].items() if i["kind"] == "base"]:
        ids = sorted({a for i in variants.values() if i["base"] == base for a in i["accepted_target_ids"]})
        wrong = [r["passage_id"] for r in outputs[base]["results"] if r["passage_id"] in ids and r["label"] == APPLIES]
        base_hits[base] = {"variant_targets": ids, "wrong_applies": wrong,
                           "all_applies": [r["passage_id"] for r in outputs[base]["results"] if r["label"] == APPLIES]}
    return {"variants": per_variant, "bases": base_hits,
            "A1": sum(v["ok"] for v in per_variant.values()), "of": len(per_variant),
            "A2": sum(len(b["wrong_applies"]) for b in base_hits.values())}


def review_sheet(key: dict, outputs: dict, ev: dict) -> str:
    lines = ["# Data audit: what retrieval and mediation did on each description", "",
             "For each item: the paragraphs J2 found, the label each got and the requirement written. Variants: is the "
             "target found and 'applies'? Bases: nothing should apply because of the variant's law.", ""]
    for cid in key["case_ids"]:
        item, out = key["items"][cid], outputs[cid]
        head = (f"## {cid} (variant of {item['base']}, target {item['target_passage_id']}: "
                f"{ev['variants'][cid]['step']})" if item["kind"] == "variant"
                else f"## {cid} (plain base; wrong 'applies' on its variants' targets: "
                     f"{ev['bases'][cid]['wrong_applies'] or 'none'})")
        lines += [head, ""]
        if item["kind"] == "variant":
            lines += [f"Added sentence: {item['added_text']}", "", f"Expected step: {item['expected_step']}", ""]
        for r in out["results"]:
            extra = (f" (sentence {r['sentence']})" if r["label"] == APPLIES and r.get("sentence") else
                     f" (open: {r['missing']})" if r["label"] == MAY_APPLY else "")
            lines.append(f"- [{r['passage_id']}] **{r['label']}**{extra}"
                         + (f": {r['requirement']}" if r.get("requirement") else ""))
        lines += [""] if out["results"] else ["- (J2 found no paragraph)", ""]
    return "\n".join(lines)


def rules(config: dict, folder: Path) -> dict:
    try:
        check_prereg(config)
        key = load_key(config)
    except ValueError as e:
        sys.exit(f"Not started: {e}")
    outputs = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in sorted((folder / "runs").glob("*.json"))}
    missing = [c for c in key["case_ids"] if c not in outputs]
    if missing:
        sys.exit(f"Not started: the mediation is not finished (missing {missing})")
    spec = config["final_run"]["audit"]["rules"]
    ev = evaluate(key, outputs)
    a1, a2 = ev["A1"] >= spec["a1_min"], ev["A2"] <= spec["a2_max"]
    v = ev["variants"]
    lines = ["DATA AUDIT (docs/prereg_data_audit_20nov.md)", "",
             f"A1 variants found AND 'applies': {ev['A1']}/{ev['of']} (needs >= {spec['a1_min']})  "
             f"{'PASS' if a1 else 'FAIL'}",
             f"   found {sum(x['found'] for x in v.values())}/{ev['of']}; applies among found "
             f"{ev['A1']}/{sum(x['found'] for x in v.values())}",
             f"   development {sum(x['ok'] for x in v.values() if x['group'] == 'development')}/"
             f"{sum(x['group'] == 'development' for x in v.values())}, never used "
             f"{sum(x['ok'] for x in v.values() if x['group'] == 'never_used')}/"
             f"{sum(x['group'] == 'never_used' for x in v.values())}",
             f"A2 bases with a variant's target 'applies': {ev['A2']} (needs <= {spec['a2_max']})  "
             f"{'PASS' if a2 else 'FAIL'}", "", "Every variant:"]
    lines += [f"  {c:<5} {x['target']:<16} {x['step']}" for c, x in v.items()]
    lines += ["", "Every 'applies' on a base (any paragraph; reported, no rule):"]
    lines += [f"  {b:<3} {x['all_applies'] or '-'}" + (f"   WRONG: {x['wrong_applies']}" if x["wrong_applies"] else "")
              for b, x in ev["bases"].items()]
    lines += ["", "RESULT: PASS - the real run may start (smoke run first)" if a1 and a2 else
              "RESULT: FAIL - no generation; assign each miss to a cause first (prereg section 4)"]
    (folder / "report.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (folder / "result.json").write_text(json.dumps(ev | {"pass": a1 and a2}, indent=2) + "\n", encoding="utf-8")
    (folder / "review.md").write_text(review_sheet(key, outputs, ev) + "\n", encoding="utf-8")
    print("\n".join(lines).encode("ascii", "replace").decode("ascii") + f"\nSaved in {folder}")
    return ev | {"pass": a1 and a2}


def main(argv: list[str] | None = None, llm=None, config: dict | None = None):
    config = config or load_config()
    parser = argparse.ArgumentParser(description="Data audit of the final dataset (mediation = REAL RUN only).")
    parser.add_argument("step", choices=["mediation", "rules"])
    parser.add_argument("--resume", help="an earlier mediation folder to continue")
    parser.add_argument("--mediation", help="for rules: the mediation output folder")
    args = parser.parse_args(argv)
    if args.step == "rules":
        if not args.mediation:
            parser.error("rules needs --mediation <folder>")
        return rules(config, Path(args.mediation))
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out_dir = Path(args.resume) if args.resume else project_path(config["final_run"]["audit"]["output_dir"]) / stamp
    return mediation(config, out_dir, llm)


if __name__ == "__main__":
    main()
