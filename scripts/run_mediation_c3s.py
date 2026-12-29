"""Test of the simple mediation C3s (docs/prereg_mediation_simple_18nov.md sections 5-7). MEDIATION ONLY, no BPMN
generation. It calls the OpenAI API (gpt-6-luna): run it only on a "REAL RUN" instruction.

Inputs (76 processes, built without any model call):
  FV-F items     FF01-FF30, each with J2's frozen list (config c3s.fvf_lists); the look-alikes FF21-FF25 also get
                 every paragraph of their look-alike laws (key decoy_articles), after J2's list
  FV-F bases     each item's base process (data/fresh_validation_f_bases/B<n>.txt) with the SAME list as its item
  dev variants   the 8 development variants with their setting-O lists (mediation_test.top5_file)
  dev bases      their base cases (data/cases/<base>/description.txt) with the same lists
Before anything runs: the prompt and block layout must have their pre-registered SHA-256, J2's frozen file must match
its manifest, and the FV-F key must have its config hash.

Rules (section 6): S1 FV-F targets in J2's lists marked "applies" >= 14 of 18; S2 look-alikes with a look-alike law
marked "applies" <= 1 of 5; S3 dev targets "applies" >= 6 of 8; S4 dev bases with the target NOT "applies" >= 7 of 8.

Outputs in c3s.output_dir/<UTC time>/: runs/<run id>.json (every result + the knowledge block), logs/ (every model
call), report.txt, summary.json. Passing --resume <folder> continues a stopped run (finished processes are skipped).

Run from the project root:  .venv\\Scripts\\python.exe -m scripts.run_mediation_c3s [--resume <folder>]
"""

import argparse
import collections
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from src.config import load_config, project_path
from src.mediation.c3s_block import build_block, load_template
from src.mediation.c3s_checks import APPLIES, C3sMediator
from src.rag_v3_steps import article_id_of
from src.retrieval.dense_rag_sets import lf_sha256, load_frozen
from src.retrieval.legal_question_judge import split_sentences
from src.retrieval.passage import load_passages


def check_inputs(config: dict) -> None:
    spec = config["c3s"]
    for name in ("prompt", "block_template"):
        if lf_sha256(project_path(spec[name])) != spec[f"{name}_sha256"]:
            raise ValueError(f"{spec[name]} differs from its pre-registered SHA-256 {spec[f'{name}_sha256']}")
    fvf = config["dense_rag"]["test_sets"]["fvf"]
    if lf_sha256(project_path(fvf["key"])) != fvf["key_sha256"]:
        raise ValueError("the FV-F key differs from its config hash")


def build_runs(config: dict, corpus: dict) -> list[dict]:
    """Every process of the test: run id, set, role, description, passages (corpus objects), and what to score."""
    by_article = collections.defaultdict(list)
    for pid in corpus:
        by_article[article_id_of(pid)].append(pid)
    fvf = config["dense_rag"]["test_sets"]["fvf"]
    key = json.loads(project_path(fvf["key"]).read_text(encoding="utf-8"))
    lists, _ = load_frozen(project_path(config["c3s"]["fvf_lists"]))
    bases_dir = project_path(fvf["cases_dir"]).parent / (Path(fvf["cases_dir"]).name + "_bases")
    runs = []
    for role in ("item", "base"):
        for iid, item in key.items():
            ids = [p["passage_id"] for p in lists[iid]["passages"]]
            for decoy in item.get("decoy_articles") or []:
                ids += [pid for pid in by_article[decoy] if pid not in ids]
            text = (project_path(fvf["cases_dir"]) / iid / "description.txt" if role == "item"
                    else bases_dir / f"{item['base'].split(':')[1]}.txt").read_text(encoding="utf-8")
            runs.append({"run_id": f"fvf_{role}_{iid}", "set": "fvf", "role": role, "item": iid, "description": text,
                         "passages": [corpus[i] for i in ids], "targets": item["accepted_target_ids"],
                         "decoys": item.get("decoy_articles") or [], "shape": item["shape"],
                         "added": [item["added_sentence"]]})
    top5 = json.loads(project_path(config["mediation_test"]["top5_file"]).read_text(encoding="utf-8"))["variants"]
    cases = project_path(config["paths"]["cases"])
    for role in ("item", "base"):
        for vid in config["mediation_test"]["development_variants"]:
            v = top5[vid]
            folder = vid if role == "item" else v["base_case"]
            runs.append({"run_id": f"dev_{role}_{vid}", "set": "dev", "role": role, "item": vid,
                         "description": (cases / folder / config["paths"]["case_description_file"]).read_text(
                             encoding="utf-8"),
                         "passages": [corpus[p["passage_id"]] for p in v["O"]], "targets": v["accepted_target_ids"],
                         "decoys": [], "shape": "dev", "added": split_sentences(v["added_text"])})
    return runs


def run_all(runs: list[dict], mediator: C3sMediator, template: dict, out_dir: Path) -> dict:
    (out_dir / "runs").mkdir(parents=True, exist_ok=True)
    outputs = {}
    for run in runs:
        path = out_dir / "runs" / f"{run['run_id']}.json"
        if path.exists():
            outputs[run["run_id"]] = json.loads(path.read_text(encoding="utf-8"))
            continue
        result = mediator.mediate(run["run_id"], run["description"], run["passages"])
        result["block"] = build_block(result["results"], template)
        result["passage_ids"] = [p.id for p in run["passages"]]
        path.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        outputs[run["run_id"]] = result
        print(f"{run['run_id']:<16} " + " ".join(f"{r['passage_id']}={r['label']}" for r in result["results"]),
              flush=True)
    return outputs


def label_of(output: dict, ids) -> str | None:
    """The best final label among the given ids (applies > may apply > does not apply); None if none is in the list."""
    labels = [r["label"] for r in output["results"] if r["passage_id"] in ids]
    for wanted in ("applies", "may apply", "does not apply"):
        if wanted in labels:
            return wanted
    return None


def from_added(output: dict, run: dict, ids) -> bool:
    """True if an "applies" for one of ids names a sentence that is an added sentence."""
    added = {s.strip() for s in run["added"]}
    return any(r["label"] == APPLIES and r["passage_id"] in ids and r["sentence"]
               and output["sentences"][r["sentence"] - 1].strip() in added for r in output["results"])


def evaluate(runs: list[dict], outputs: dict, rules: dict) -> tuple[dict, list[str]]:
    by_id = {r["run_id"]: r for r in runs}
    item = lambda s, i: (by_id[f"{s}_item_{i}"], outputs[f"{s}_item_{i}"])   # noqa: E731
    base = lambda s, i: (by_id[f"{s}_base_{i}"], outputs[f"{s}_base_{i}"])   # noqa: E731
    fvf_ids = sorted({r["item"] for r in runs if r["set"] == "fvf"})
    dev_ids = [r["item"] for r in runs if r["set"] == "dev" and r["role"] == "item"]
    in_list = [i for i in fvf_ids if item("fvf", i)[0]["targets"]
               and set(item("fvf", i)[0]["targets"]) & set(outputs[f"fvf_item_{i}"]["passage_ids"])]
    s1 = [i for i in in_list if label_of(item("fvf", i)[1], item("fvf", i)[0]["targets"]) == APPLIES]
    looks = [i for i in fvf_ids if item("fvf", i)[0]["decoys"]]
    s2 = [i for i in looks if any(r["label"] == APPLIES and article_id_of(r["passage_id"]) in item("fvf", i)[0]["decoys"]
                                  for r in item("fvf", i)[1]["results"])]
    s3 = [v for v in dev_ids if label_of(item("dev", v)[1], item("dev", v)[0]["targets"]) == APPLIES]
    s4 = [v for v in dev_ids if label_of(base("dev", v)[1], base("dev", v)[0]["targets"]) != APPLIES]
    r = {"S1": {"value": len(s1), "of": len(in_list), "items": s1, "pass": len(s1) >= rules["s1_min"]},
         "S2": {"value": len(s2), "of": len(looks), "items": s2, "pass": len(s2) <= rules["s2_max"]},
         "S3": {"value": len(s3), "of": len(dev_ids), "items": s3, "pass": len(s3) >= rules["s3_min"]},
         "S4": {"value": len(s4), "of": len(dev_ids), "items": s4, "pass": len(s4) >= rules["s4_min"]}}
    r["pass"] = all(r[k]["pass"] for k in ("S1", "S2", "S3", "S4"))
    yes = lambda v: "PASS" if v else "FAIL"   # noqa: E731
    lines = ["C3s mediation test (docs/prereg_mediation_simple_18nov.md)", "",
             f"S1 FV-F targets 'applies': {len(s1)}/{len(in_list)} (>= {rules['s1_min']}) {yes(r['S1']['pass'])}",
             f"S2 look-alikes with a look-alike law 'applies': {len(s2)}/{len(looks)} (<= {rules['s2_max']}) "
             f"{yes(r['S2']['pass'])} {s2}",
             f"S3 dev targets 'applies': {len(s3)}/{len(dev_ids)} (>= {rules['s3_min']}) {yes(r['S3']['pass'])}",
             f"S4 dev bases target NOT 'applies': {len(s4)}/{len(dev_ids)} (>= {rules['s4_min']}) {yes(r['S4']['pass'])}",
             f"RESULT: C3s {'PASSES' if r['pass'] else 'FAILS'}", "", "Reported (no rule):"]
    for s, ids in (("fvf", in_list), ("dev", dev_ids)):
        strict = [i for i in ids if from_added(item(s, i)[1], item(s, i)[0], item(s, i)[0]["targets"])]
        lines.append(f"  {s}: 'applies' with the key fact in the added sentence: {len(strict)}/{len(ids)}")
    for i in fvf_ids:
        run, out = item("fvf", i)
        if run["targets"]:
            lines.append(f"  {i} target: {label_of(out, run['targets'])}; base: "
                         f"{label_of(base('fvf', i)[1], run['targets'])}")
    for v in dev_ids:
        lines.append(f"  {v} target: {label_of(item('dev', v)[1], item('dev', v)[0]['targets'])}; base: "
                     f"{label_of(base('dev', v)[1], item('dev', v)[0]['targets'])}")
    neutral = [i for i in fvf_ids if item("fvf", i)[0]["shape"] == "neutral"]
    lines.append("  neutral items, 'applies' from the added sentence: " + ", ".join(
        f"{i} {sum(1 for x in item('fvf', i)[1]['results'] if x['label'] == APPLIES and x['sentence'] and item('fvf', i)[1]['sentences'][x['sentence'] - 1].strip() == item('fvf', i)[0]['added'][0].strip())}"
        for i in neutral))
    counts = collections.Counter()
    for out in outputs.values():
        for x in out["results"]:
            counts[x["label"]] += 1
            for c in x["checks"]:
                counts["check " + c.split(":")[0]] += 1
    lines.append("  labels and checks over all processes: " + ", ".join(f"{k} {v}" for k, v in sorted(counts.items())))
    lines.append("  calls: " + str(sum(o["calls"] for o in outputs.values())) + ", answers that stayed invalid: "
                 + str(sum(1 for o in outputs.values() if o["answer_failed"])))
    return r, lines


def main(argv: list[str] | None = None, llm=None, out_dir: Path | None = None) -> dict:
    parser = argparse.ArgumentParser(description="C3s mediation test (REAL RUN only).")
    parser.add_argument("--resume", help="an earlier output folder to continue")
    args = parser.parse_args(argv)
    config = load_config()
    spec = config["c3s"]
    try:
        check_inputs(config)
    except ValueError as e:
        sys.exit(f"Not started: {e}")
    corpus = {p.id: p for p in load_passages(project_path(config["study2_corpus"]["passages"]))}
    runs = build_runs(config, corpus)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out_dir = Path(args.resume) if args.resume else (out_dir or project_path(spec["output_dir"]) / stamp)
    from src.agents.c3s_mediation_agent import C3sMediationAgent
    from src.logger import RunLogger
    from src.retrieval.text_processing import load_stopwords
    if llm is None:
        from dotenv import load_dotenv
        from src.llm.openai_llm import OpenAILLM
        load_dotenv(project_path(config["paths"]["env_file"]))
        llm = OpenAILLM.from_config(config)
    log_dir = out_dir / "logs"
    agent = C3sMediationAgent(llm, RunLogger(log_dir, "C3S", out_dir.name,
                                             part=1 + len(list(log_dir.glob("C3S_*.jsonl")))),
                              template_path=project_path(spec["prompt"]))
    stopwords = load_stopwords(config["retrieval"]["stopwords_language"], project_path(config["paths"]["nltk_data"]))
    mediator = C3sMediator(agent, stopwords, spec["key_fact_min_share"], spec["requirement_max_sentences"],
                           spec["requirement_max_words"], spec["requirement_banned_phrases"])
    outputs = run_all(runs, mediator, load_template(project_path(spec["block_template"])), out_dir)
    result, lines = evaluate(runs, outputs, spec["rules"])
    lines.append(f"  this session: model calls {getattr(llm, 'calls', None)}, tokens {getattr(llm, 'total_tokens', None)}")
    (out_dir / "report.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (out_dir / "summary.json").write_text(json.dumps({"rules": result, "prereg": "docs/prereg_mediation_simple_18nov.md",
                                                      "model": getattr(llm, "model", None),
                                                      "calls": getattr(llm, "calls", None),
                                                      "tokens": getattr(llm, "total_tokens", None)}, indent=2) + "\n",
                                          encoding="utf-8")
    print("\n".join(lines) + f"\nSaved in {out_dir}")
    return result


if __name__ == "__main__":
    main()
