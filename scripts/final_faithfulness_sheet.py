"""Faithfulness check sheet for the FINAL run's requirement sentences (RQ2.1; audit 15 Dec, item 5). No model call.

  sample   every non-empty requirement of an "applies" or "may apply" paragraph in the C3 mediation files of
           final_rep1..3 (results/runs/<run>/C3/mediation/<case>.json), as sorted (run, case, passage id) triples;
           random.Random(42).sample of 30 of them (the November Check B rule: same seed, same size)
  sheet    one item per sentence: the process sentence the mediation tied it to, the open condition (may apply only),
           the paragraph text from the frozen corpus and the requirement sentence; Lina writes yes / no / unclear,
           with the question of prompts/requirement_check_s.txt. The full descriptions are listed once at the end.
  score    reads Lina's answers back from the sheet and counts them (`--score`).

Output: results/final/faithfulness/sample.json and check_sheet.md (never overwritten; --score only reads).

Run from the project root:
    .venv\\Scripts\\python.exe -m scripts.final_faithfulness_sheet
    .venv\\Scripts\\python.exe -m scripts.final_faithfulness_sheet --score
"""

import argparse
import json
import random
import re
import sys
from pathlib import Path

from src.config import load_config, project_path
from src.retrieval.passage import load_passages

RUNS = ("final_rep1", "final_rep2", "final_rep3")
SEED, SIZE = 42, 30
LABELS = ("applies", "may apply")
OUT_DIR = Path("results/final/faithfulness")


def load_mediation(runs_dir: Path) -> dict:
    """{(run, case): mediation file} for every C3 case of the final runs."""
    files = {}
    for run in RUNS:
        for path in sorted((runs_dir / run / "C3" / "mediation").glob("*.json")):
            files[(run, path.stem)] = json.loads(path.read_text(encoding="utf-8"))
    return files


def sample_sentences(files: dict, size: int = SIZE, seed: int = SEED) -> list[dict]:
    triples = sorted((run, case, r["passage_id"]) for (run, case), d in files.items() for r in d["results"]
                     if r["label"] in LABELS and (r.get("requirement") or "").strip())
    chosen = random.Random(seed).sample(triples, min(size, len(triples)))
    sample = []
    for k, (run, case, pid) in enumerate(chosen, start=1):
        d = files[(run, case)]
        r = next(x for x in d["results"] if x["passage_id"] == pid)
        n = r.get("sentence")
        sentence = d["sentences"][n - 1] if isinstance(n, int) and 1 <= n <= len(d["sentences"]) else ""
        sample.append({"k": k, "run": run, "case": case, "passage_id": pid, "label": r["label"],
                       "process_sentence": sentence, "open_condition": r.get("missing") or "",
                       "requirement": r["requirement"]})
    return sample, len(triples)


def sheet_text(sample: list[dict], population: int, corpus: dict, files: dict) -> str:
    lines = [f"# Faithfulness check: {len(sample)} requirement sentences of the final run (seed {SEED})", "",
             f"Drawn at random from all {population} requirement sentences that the mediation wrote in C3 of "
             "final_rep1-3 (paragraphs labelled \"applies\" or \"may apply\").", "",
             "**Question:** is the sentence faithful to the law paragraph, for this business?",
             "- **yes**: everything the sentence requires is in the paragraph, or follows directly from it.",
             "- **no**: it adds a duty, number, deadline, exception or fact that is not in the paragraph or the "
             "process, leaves out an important part, contradicts the paragraph, or is about something else.",
             "- **unclear**: you cannot tell.", "",
             "Write yes, no or unclear after **Lina:** (a short reason helps for no). "
             "The full process descriptions are at the end.", ""]
    for s in sample:
        sentence = s["process_sentence"] or ("(none: a \"may apply\" paragraph has no key sentence; see the "
                                             f"description of case {s['case']} at the end)")
        lines += [f"## {s['k']}", "", f"**Process sentence:** {sentence}", ""]
        if s["label"] == "may apply":
            lines += [f"**Open condition** (the sentence only holds once this is true): {s['open_condition']}", ""]
        lines += [f"**Law paragraph** ({s['passage_id']}):", "", "> " + corpus[s["passage_id"]].text.strip()
                  .replace("\n", "\n> "), "", f"**Requirement sentence:** {s['requirement']}", "",
                  "Lina: ", "", f"<sub>{s['run']}/C3/{s['case']}, {s['label']}</sub>", ""]
    lines += ["---", "", "# Process descriptions", ""]
    for case in sorted({s["case"] for s in sample}):
        d = next(files[(run, case)] for run in RUNS if (run, case) in files)
        lines += [f"## Case {case}", ""] + [f"{i}. {t}" for i, t in enumerate(d["sentences"], start=1)] + [""]
    return "\n".join(lines)


def short_law_name(passage_id: str) -> str:
    """'GDPR-Art5-1-e' -> 'GDPR Art. 5(1)(e)'."""
    law, art, *rest = passage_id.split("-")
    return f"{law} Art. {art[3:]}" + "".join(f"({x})" for x in rest)


def simple_sheet_text(sample: list[dict], corpus: dict) -> str:
    """Shorter sheet (Lina, 19 Dec): the same 30 items and numbers, grouped by law paragraph so each paragraph is
    shown once; one line of context per item instead of the full descriptions."""
    lines = ["# Faithfulness check (30 sentences)", "",
             "Read the law text, then each sentence below it.",
             "**Does the law text say this?** Write **yes**, **no** or **unclear** after **Lina:**.",
             "(no = the sentence adds something, leaves out something important, or says something else)", ""]
    groups: dict[str, list[dict]] = {}
    for s in sample:
        groups.setdefault(s["passage_id"], []).append(s)
    for pid, items in groups.items():
        text = corpus[pid].text.strip().split("\n", 1)
        body = text[1] if len(text) > 1 else text[0]       # drop the "<law name> - Article n: title" header line
        lines += ["---", "", f"## {short_law_name(pid)}", "", "> " + body.strip().replace("\n", "\n> "), ""]
        for s in items:
            context = (f"only if {s['open_condition']}" if s["label"] == "may apply" and s["open_condition"]
                       else s["process_sentence"])
            lines += [f"**{s['k']}.** {s['requirement']}", ""]
            if context:
                lines += [f"<sub>Case {s['case']}: {context}</sub>", ""]
            lines += ["Lina: ", ""]
    return "\n".join(lines)


def score(sheet: Path) -> dict:
    answers = re.findall(r"^Lina:[ \t]*(.*)$", sheet.read_text(encoding="utf-8"), flags=re.M)
    counts = {"yes": 0, "no": 0, "unclear": 0, "blank": 0, "other": 0}
    for a in answers:
        word = a.strip().lower().split()[0].strip(".,;:()") if a.strip() else "blank"
        counts[word if word in counts else "other"] += 1
    return {"items": len(answers), **counts}


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Faithfulness check sheet of the final run (no model call).")
    parser.add_argument("--score", action="store_true", help="count Lina's answers in the existing sheet")
    parser.add_argument("--simple", action="store_true",
                        help="write check_sheet_simple.md from the existing sample.json (same 30 items)")
    args = parser.parse_args(argv)
    out_dir = project_path(OUT_DIR)
    sheet = out_dir / ("check_sheet_simple.md" if args.simple else "check_sheet.md")
    if args.simple and not args.score:
        if sheet.exists():
            sys.exit(f"{sheet} exists; it is never overwritten")
        config = load_config()
        corpus = {p.id: p for p in load_passages(project_path(config["study2_corpus"]["passages"]))}
        sample = json.loads((out_dir / "sample.json").read_text(encoding="utf-8"))["sample"]
        sheet.write_text(simple_sheet_text(sample, corpus), encoding="utf-8")
        print(f"{len(sample)} sentences -> {sheet}")
        return
    if args.score:
        print(json.dumps(score(sheet), indent=2))
        return
    if sheet.exists():
        sys.exit(f"{sheet} exists; it is never overwritten")
    config = load_config()
    corpus = {p.id: p for p in load_passages(project_path(config["study2_corpus"]["passages"]))}
    files = load_mediation(project_path(config["final_run"]["runs_dir"]))
    sample, population = sample_sentences(files)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "sample.json").write_text(json.dumps({"runs": RUNS, "seed": SEED, "population": population,
                                                     "sample": sample}, indent=2, ensure_ascii=False) + "\n",
                                         encoding="utf-8")
    sheet.write_text(sheet_text(sample, population, corpus, files), encoding="utf-8")
    print(f"{len(sample)} of {population} sentences -> {sheet}")


if __name__ == "__main__":
    main()
