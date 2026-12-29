"""Placement check of the legal tasks (FIX_LOG M129, frozen plan docs/prereg_placement_20dec.md).

Behavioral similarity only compares tasks that match the reference, so added legal tasks never enter it. This
script asks for every legal task (and every target step) of every usable model:
  A. connected?  code: reachable from a start event AND an end event is reachable from it (no model call)
  B. right place? a judge (Gemini API, temperature 0) sees the description, the task and the model's task order,
     never the condition, the law text, the knowledge block, the reference or any result.

Commands (python -m scripts.placement_judge <command>):
  export    build the items (connection check, flow order), shuffle them (seed) and cut batches. No model call.
  judge     send the batches to Gemini; finished batches are skipped (resume); one retry round for missing ids.
            Model call: only after a message from Lina starting with "REAL RUN".
  sheets    Lina's 20-item sheet and the 40-item prompt for a fresh Claude chat. No model call.
  score     measures 1-3 of the plan, agreement with Lina and Claude. No model call.
"""

import argparse
import csv
import hashlib
import json
import random
import re
import tempfile
import time
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

from src.bpmn_graph import BPMNGraph
from src.config import load_config, project_path
from src.di_rescue import DIRescue
from src.evaluate_study2 import results_path
from src.logger import RunLogger
from src.statistics import holm, rank_biserial, wilcoxon_test

VERDICTS = ("right place", "wrong place", "cannot tell")
COMPONENT = "PlacementJudge"


# ---------------------------------------------------------------- paths and files

def out_dir(config: dict) -> Path:
    return project_path(results_path(config["placement"]["output_dir"]))


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_prereg(config: dict) -> None:
    """The plan must be frozen and unchanged before items are exported or judged."""
    pc = config["placement"]
    expected = pc["prereg_sha256"]
    actual = sha256_file(project_path(pc["prereg"]))
    if expected != actual:
        raise ValueError(f"{pc['prereg']} has SHA-256 {actual}, config says {expected}: plan not frozen or changed")


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(path)


# ---------------------------------------------------------------- step A: the model as a graph

def load_graph(case_dir: Path, config: dict, rescue: DIRescue) -> BPMNGraph | None:
    """The scored model of one run (valid file, or its rescued copy); None if there is no usable model."""
    paths = config["paths"]
    validation_path = case_dir / paths["validation_file"]
    if not validation_path.exists():
        return None
    validation = json.loads(validation_path.read_text(encoding="utf-8"))
    if not validation.get("generation_succeeded"):
        return None
    generated = case_dir / paths["generated_bpmn_file"]
    flows = config["evaluation"]["message_flows_as_order"]
    with tempfile.TemporaryDirectory() as work:
        path = generated if validation.get("valid") else rescue.rescue(generated, Path(work))
        if path is None or not Path(path).exists():
            return None
        return BPMNGraph.from_file(path, flows)


def connected_nodes(graph: BPMNGraph) -> set[str]:
    """Nodes reachable from a start event from which an end event can be reached (all flows, loops included)."""
    forward, backward = defaultdict(list), defaultdict(list)
    for s, t in graph.edges:
        forward[s].append(t)
        backward[t].append(s)

    def walk(starts, nxt):
        seen, todo = set(starts), list(starts)
        while todo:
            for m in nxt[todo.pop()]:
                if m not in seen:
                    seen.add(m)
                    todo.append(m)
        return seen

    starts = [n for n, t in graph.types.items() if t == "startEvent"]
    ends = [n for n, t in graph.types.items() if t == "endEvent"]
    return walk(starts, forward) & walk(ends, backward)


def neighbour_tasks(graph: BPMNGraph, node: str, links: dict) -> list[str]:
    """The nearest tasks before (links = predecessors) or after (links = successors) a node, past events/gateways."""
    found, seen, todo = [], {node}, list(links[node])
    while todo:
        n = todo.pop(0)
        if n in seen:
            continue
        seen.add(n)
        if n in graph.tasks:
            found.append(graph.names[n] or n)
        else:
            todo.extend(links[n])
    return list(dict.fromkeys(found))


def task_order(graph: BPMNGraph) -> list[str]:
    """Task ids in flow order (topological order of the loop-free graph). Tasks that are not connected to a
    start and an end event have no place in the flow, so they come last; unordered tasks after them."""
    connected = connected_nodes(graph)
    ordered = [n for n in graph.order if n in graph.tasks]
    ordered = [n for n in ordered if n in connected] + [n for n in ordered if n not in connected]
    return ordered + [n for n in graph.tasks if n not in ordered]


def find_task(graph: BPMNGraph, name: str) -> tuple[str | None, int]:
    """The first task (flow order) whose label equals name; and how many tasks carry that label."""
    hits = [n for n in task_order(graph) if (graph.names.get(n) or "").strip() == name.strip()]
    return (hits[0] if hits else None), len(hits)


# ---------------------------------------------------------------- export

def target_tasks(eval_csv: Path) -> dict[tuple, str]:
    """(run, condition, case) -> task the target-step judge named, for variant models with the step present."""
    out = {}
    with open(eval_csv, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if str(r.get("target_step_present")).strip().lower() in ("true", "1", "1.0") and r.get("target_step_task"):
                out[(r["run_id"], r["condition"], r["case_id"])] = r["target_step_task"].strip()
    return out


def build_items(config: dict) -> list[dict]:
    """One item per legal task (classifier) and per target task, of every usable model; with step A done."""
    pc = config["placement"]
    rescue = DIRescue()
    items = []
    for study, sc in pc["studies"].items():
        targets = target_tasks(project_path(results_path(sc["evaluation_csv"])))
        for run in sc["runs"]:
            records = json.loads(project_path(results_path(f"{sc['legal_tasks_dir']}/{run}.json"))
                                 .read_text(encoding="utf-8"))["records"]
            keys = set(records) | {f"{c}/{k}" for (r, c, k) in targets if r == run}
            for key in sorted(keys):
                condition, case = key.split("/", 1)
                if condition not in pc["conditions"]:
                    continue
                record = records.get(key, {})
                legal = list(record.get("legal_tasks") or []) if record.get("check") == "ok" else []
                target = targets.get((run, condition, case))
                names = list(dict.fromkeys(legal + ([target] if target else [])))
                if not names:
                    continue
                case_dir = project_path(results_path(config["paths"]["runs"])) / run / condition / case
                graph = load_graph(case_dir, config, rescue)
                if graph is None:
                    continue
                connected = connected_nodes(graph)
                order = task_order(graph)
                description = (project_path(sc["cases_dir"]) / case / config["paths"]["case_description_file"]) \
                    .read_text(encoding="utf-8").strip()
                for name in names:
                    node, n_same = find_task(graph, name)
                    items.append({
                        "study": study, "run": run, "condition": condition, "case": case,
                        "kind": "variant" if "." in case else "base",
                        "task": name, "is_legal": name in legal, "is_target": name == target,
                        "found_in_model": node is not None, "n_same_name": n_same,
                        "connected": bool(node and node in connected),
                        "description": description,
                        "order": [graph.names[n] or n for n in order],
                        "position": order.index(node) if node else None,
                        "before": neighbour_tasks(graph, node, graph.predecessors) if node else [],
                        "after": neighbour_tasks(graph, node, graph.successors) if node else [],
                    })
    rng = random.Random(pc["seed"])
    rng.shuffle(items)
    for i, item in enumerate(items, 1):
        item["id"] = f"P{i:03d}"
    return items


def render_item(item: dict) -> str:
    """The text the judge sees for one item (no condition, run, law or result)."""
    lines = [f"--- Item {item['id']} ---", "Process description:", item["description"], "",
             f"Step: {item['task']}", "Tasks of the model in flow order:"]
    for i, name in enumerate(item["order"]):
        lines.append(f"{'>>' if i == item['position'] else '  '} {i + 1}. {name}")
    lines.append(f"Directly before the step: {'; '.join(item['before']) or '(nothing: first task)'}")
    lines.append(f"Directly after the step: {'; '.join(item['after']) or '(nothing: last task)'}")
    return "\n".join(lines)


def judged_items(items: list[dict]) -> list[dict]:
    """Only items whose task was found in the model go to the judge (others cannot be placed)."""
    return [it for it in items if it["found_in_model"]]


def batches_of(items: list[dict], size: int) -> list[list[dict]]:
    todo = judged_items(items)
    return [todo[i:i + size] for i in range(0, len(todo), size)]


def build_prompt(config: dict, batch: list[dict]) -> str:
    template = project_path(config["placement"]["prompt"]).read_text(encoding="utf-8")
    return template.replace("{items}", "\n\n".join(render_item(it) for it in batch))


def export(config: dict) -> dict:
    check_prereg(config)
    items = build_items(config)
    out = out_dir(config)
    write_json(out / "items.json", items)
    counts = Counter((it["study"], it["condition"], it["kind"]) for it in items)
    summary = {"n_items": len(items), "n_judged": len(judged_items(items)),
               "n_not_found": sum(1 for it in items if not it["found_in_model"]),
               "n_not_connected": sum(1 for it in items if it["found_in_model"] and not it["connected"]),
               "n_batches": len(batches_of(items, config["placement"]["batch_size"])),
               "per_study_condition_kind": {"/".join(k): v for k, v in sorted(counts.items())}}
    write_json(out / "export_summary.json", summary)
    return summary


# ---------------------------------------------------------------- step B: the judge

def parse_answer(raw: str, ids: list[str]) -> tuple[dict, list[str]]:
    """Valid verdicts by id, and the ids that are missing, duplicated or invalid."""
    text = raw.strip()
    match = re.search(r"\{.*\}", text, re.S)
    try:
        answers = json.loads(match.group(0))["answers"] if match else []
    except (json.JSONDecodeError, KeyError, TypeError):
        answers = []
    seen = Counter(a.get("id") for a in answers if isinstance(a, dict))
    good = {}
    for a in answers:
        if not isinstance(a, dict):
            continue
        verdict = str(a.get("verdict", "")).strip().lower()
        if a.get("id") in ids and seen[a.get("id")] == 1 and verdict in VERDICTS:
            good[a["id"]] = {"verdict": verdict, "reason": str(a.get("reason", "")).strip()}
    return good, [i for i in ids if i not in good]


def make_llm(config: dict, client=None):
    from dotenv import load_dotenv
    from src.llm.gemini_llm import GeminiLLM
    load_dotenv(project_path(config["paths"]["env_file"]))
    pc, llm = config["placement"], config["llm"]
    return GeminiLLM(pc["model"], pc["temperature"], pc["max_tokens"], pc["api_max_retries"],
                     llm["api_initial_wait_seconds"], pc["pause_between_calls_seconds"], client=client)


def new_logger(config: dict) -> RunLogger:
    log_dir = project_path(results_path(config["placement"]["log_dir"]))
    part = 1
    while (log_dir / f"PLACEMENT_placement_gemini{'' if part == 1 else f'_part{part}'}.jsonl").exists():
        part += 1
    return RunLogger(log_dir, "PLACEMENT", "placement_gemini", part=part)


def call_batch(config: dict, llm, logger: RunLogger, name: str, batch: list[dict], listed: str | None) -> dict:
    prompt = build_prompt(config, batch)
    ids = [it["id"] for it in batch]
    start = time.monotonic()
    raw = llm.complete(prompt)
    served = llm.model_for_log
    if not served.startswith(config["placement"]["model"]):
        raise ValueError(f"Gemini answered with model {served!r}, not {config['placement']['model']!r}; nothing saved")
    good, missing = parse_answer(raw, ids)
    logger.log_call(case_id=name, component=COMPONENT, model=served, temperature=llm.temperature, prompt=prompt,
                    raw_output=raw, parsed_output={"answers": good, "missing": missing}, valid_json=not missing,
                    retries=0, duration_seconds=round(time.monotonic() - start, 2),
                    finish_reason=llm.last_finish_reason)
    record = {"batch": name, "ids": ids, "answers": good, "missing": missing, "model_version": served,
              "listed_version": listed, "finish_reason": llm.last_finish_reason,
              "judged_at": datetime.now(timezone.utc).isoformat(), "prompt_sha256":
              hashlib.sha256(prompt.encode("utf-8")).hexdigest(), "raw_output": raw}
    write_json(out_dir(config) / "gemini" / f"{name}.json", record)
    return record


def judge(config: dict, client=None) -> dict:
    """Send every unfinished batch to Gemini, then one retry round for missing ids. Resumable."""
    check_prereg(config)
    out = out_dir(config)
    items = json.loads((out / "items.json").read_text(encoding="utf-8"))
    batches = batches_of(items, config["placement"]["batch_size"])
    llm = make_llm(config, client)
    listed = llm.listed_version()
    logger = None
    for n, batch in enumerate(batches, 1):
        if (out / "gemini" / f"batch_{n:02d}.json").exists():
            continue
        logger = logger or new_logger(config)
        call_batch(config, llm, logger, f"batch_{n:02d}", batch, listed)
    answers = collect_answers(config)
    missing = [it for it in judged_items(items) if it["id"] not in answers]
    if missing and not (out / "gemini" / "retry_01.json").exists():
        logger = logger or new_logger(config)
        for k, part in enumerate(batches_of(missing, config["placement"]["batch_size"]), 1):
            call_batch(config, llm, logger, f"retry_{k:02d}", part, listed)
    answers = collect_answers(config)
    return {"n_judged": len(judged_items(items)), "n_answered": len(answers),
            "n_still_missing": len(judged_items(items)) - len(answers), "listed_version": listed}


def collect_answers(config: dict) -> dict:
    """All valid Gemini verdicts by id (batches first, then retries)."""
    answers = {}
    for path in sorted((out_dir(config) / "gemini").glob("*.json")):
        for i, a in json.loads(path.read_text(encoding="utf-8"))["answers"].items():
            answers.setdefault(i, a)
    return answers


# ---------------------------------------------------------------- checks: Lina and Claude

def check_samples(config: dict, items: list[dict]) -> tuple[list[str], list[str]]:
    """Lina's 20 ids and Claude's 40 ids (Lina's 20 + 20 more), drawn with the plan's seed."""
    pc = config["placement"]
    ids = sorted(it["id"] for it in judged_items(items))
    rng = random.Random(pc["seed"])
    claude = rng.sample(ids, min(pc["claude_sample"], len(ids)))
    return claude[:pc["lina_sample"]], claude


def sheets(config: dict) -> dict:
    out = out_dir(config)
    items = {it["id"]: it for it in json.loads((out / "items.json").read_text(encoding="utf-8"))}
    lina, claude = check_samples(config, list(items.values()))
    lines = ["# Placement check: Lina's sheet", "",
             "For each item: is the marked step (>>) at a sensible point in the process? Keep ONE of the three",
             "answers on the `Lina:` line. Rule: after what it needs, before what depends on it, on the path",
             "where its situation happens. Judge only the position.", ""]
    for i in sorted(lina):
        lines += [render_item(items[i]), "", "Lina: right place / wrong place / cannot tell", ""]
    (out / "check_lina.md").write_text("\n".join(lines), encoding="utf-8")
    claude_dir = out / "claude_check"
    claude_dir.mkdir(parents=True, exist_ok=True)
    (claude_dir / "claude_prompt.txt").write_text(build_prompt(config, [items[i] for i in sorted(claude)]),
                                                 encoding="utf-8")
    return {"lina": len(lina), "claude": len(claude)}


def lina_answers(config: dict) -> dict:
    path = out_dir(config) / "check_lina.md"
    out, current = {}, None
    for line in path.read_text(encoding="utf-8").splitlines():
        m = re.match(r"--- Item (P\d+) ---", line)
        if m:
            current = m.group(1)
        elif line.startswith("Lina:") and current:
            v = line[5:].strip().lower()
            if v in VERDICTS:
                out[current] = v
    return out


def kappa(pairs: list[tuple[str, str]]) -> float | None:
    if not pairs:
        return None
    n = len(pairs)
    po = sum(a == b for a, b in pairs) / n
    ca, cb = Counter(a for a, _ in pairs), Counter(b for _, b in pairs)
    pe = sum(ca[v] * cb[v] for v in VERDICTS) / n ** 2
    return None if pe == 1 else (po - pe) / (1 - pe)


# ---------------------------------------------------------------- score

def placed(item: dict, answers: dict) -> bool:
    """In the right place = found, connected and judged 'right place'."""
    return item["found_in_model"] and item["connected"] and answers.get(item["id"], {}).get("verdict") == "right place"


def score(config: dict) -> dict:
    pc = config["placement"]
    out = out_dir(config)
    items = json.loads((out / "items.json").read_text(encoding="utf-8"))
    answers = collect_answers(config)
    rows = []
    for it in items:
        verdict = answers.get(it["id"], {}).get("verdict") if it["found_in_model"] else "not found"
        rows.append({k: it[k] for k in ("id", "study", "run", "condition", "case", "kind", "task", "is_legal",
                                         "is_target", "found_in_model", "connected")}
                    | {"verdict": verdict or "cannot tell (no answer)", "right_place": placed(it, answers)})
    with open(out / "placement_items.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    # measure 1: legal tasks in the right place
    m1 = defaultdict(Counter)
    for it, r in zip(items, rows):
        if it["is_legal"]:
            k = (it["study"], it["condition"], it["kind"])
            m1[k]["n"] += 1
            m1[k]["right_place"] += r["right_place"]
            m1[k]["not_connected"] += it["found_in_model"] and not it["connected"]
            m1[k]["not_found"] += not it["found_in_model"]
            m1[k][r["verdict"]] += 1
    summary = [{"study": s, "condition": c, "kind": k} | dict(v) for (s, c, k), v in sorted(m1.items())]
    with open(out / "placement_summary.csv", "w", newline="", encoding="utf-8") as f:
        fields = ["study", "condition", "kind", "n", "right_place", "wrong place", "cannot tell", "not_connected",
                  "not_found", "cannot tell (no answer)"]
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore", restval=0)
        w.writeheader()
        w.writerows(summary)

    # measure 2 + 3: target step present AND in the right place, per variant (repetitions summed)
    tests, tsp = [], []
    for study, sc in pc["studies"].items():
        counts = defaultdict(lambda: Counter())
        for (run, cond, case) in target_tasks(project_path(results_path(sc["evaluation_csv"]))):
            hit = [it for it in items if (it["study"], it["run"], it["condition"], it["case"]) == (study, run, cond, case)
                   and it["is_target"]]
            counts[case][cond] += bool(hit) and placed(hit[0], answers)
        with open(project_path(results_path(sc["evaluation_csv"])), encoding="utf-8") as f:
            variants = sorted({r["case_id"] for r in csv.DictReader(f) if "." in r["case_id"]})
        for cond in pc["conditions"]:
            tsp.append({"study": study, "condition": cond, "tsp_placed": sum(counts[v][cond] for v in variants),
                        "of": 3 * len(variants)})
        found = []
        for a, b in pc["test_pairs"]:
            d = [counts[v][a] - counts[v][b] for v in variants]
            t = wilcoxon_test(d)
            found.append({"study": study, "comparison": f"{a} vs {b}", "n": t["n"], "statistic": t["statistic"],
                          "p": t["p"], "note": t["note"], "rank_biserial": rank_biserial(d)})
        for row, ph in zip(found, holm([r["p"] for r in found])):
            row["p_holm"] = ph
        tests += found
    for name, data in (("placement_tsp.csv", tsp), ("placement_tests.csv", tests)):
        with open(out / name, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(data[0]))
            w.writeheader()
            w.writerows(data)

    # checks of the judge
    checks = {}
    lina = lina_answers(config) if (out / "check_lina.md").exists() else {}
    if lina:
        pairs = [(lina[i], answers[i]["verdict"]) for i in lina if i in answers]
        agree = sum(a == b for a, b in pairs)
        checks["lina"] = {"n": len(pairs), "agree": agree, "kappa": kappa(pairs), "pass": agree >= pc["lina_pass"]}
    claude_path = out / "claude_check" / "claude_answer.txt"
    if claude_path.exists():
        _, claude_ids = check_samples(config, items)
        good, missing = parse_answer(claude_path.read_text(encoding="utf-8"), claude_ids)
        pairs = [(good[i]["verdict"], answers[i]["verdict"]) for i in good if i in answers]
        checks["claude"] = {"n": len(pairs), "agree": sum(a == b for a, b in pairs), "kappa": kappa(pairs),
                            "missing": missing}
    write_json(out / "placement_checks.json", checks)
    return {"n_items": len(items), "n_answered": len(answers), "tsp": tsp, "tests": tests, "checks": checks}


def main(argv: list[str] | None = None, config: dict | None = None, client=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("command", choices=["export", "judge", "sheets", "score"])
    args = parser.parse_args(argv)
    config = config or load_config()
    result = {"export": export, "sheets": sheets, "score": score}.get(args.command)
    result = result(config) if result else judge(config, client)
    print(json.dumps(result, ensure_ascii=False, indent=1, default=str)[:4000])
    return result


if __name__ == "__main__":
    main()
