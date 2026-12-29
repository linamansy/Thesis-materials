"""Read-only check of the FV-B arms (baseline, candidate A, candidate C) against fixed rules. Writes nothing, calls no
model, and does NOT decide adoption: it only prints the numbers and PASS/FAIL per rule.

Inputs: the key (data/fresh_validation_b_key.json) and three frozen SR files (src/freeze_sr.py) for FB01-FB14, and
optionally three frozen files for the 8 dev variants. Every frozen file must match the SHA-256 in its manifest
(<name>_manifest.json); the manifest's stages_dir holds the stage file <id>.json (S1-S4) and logs/*.jsonl.

  final 20     cases[id].passages of the frozen file (rank = its "rank")
  routed       the target's article is in some step's S2 routes (stage file)
  seeds        S4 "fused" list of the stage file, first 10 (the paragraphs before parent expansion)
  time         "seconds" of the stage file: wall clock of the case's SR run (src/freeze_sr.py, since 5 Nov 2026).
               Also printed, as "model time only": the sum of duration_seconds of the case's LLM calls in
               stages_dir/logs/*.jsonl (no retrieval, reranker or --fresh unload).

Rules, each arm (A, C) against the baseline:
  R1   targets in the final 20 among the items with a target (FB01-FB09) >= baseline + 2
  R1b  gains (in the arm's final 20, not in the baseline's) among the S1 and S2 items (FB01-FB06) >= 2
  R2   baseline-found targets lost <= 1, and the median final rank of the targets found by BOTH is at most 3 places
       worse than the baseline's median of the same targets
  R3   mean distinct articles routed in S2 per case (all items) rises <= 30%, and of the decoy items (FB13, FB14) at
       most 1 has a decoy article among its 10 seeds
  R4   mean wall time per case (stage-file "seconds") <= baseline + 50%; n/a if a stage file has no "seconds"
       (frozen before the timing change)
  R5   dev: variants whose accepted target ids (accepted_target_ids, else [target_passage_id], as
       src/mediation_test.py) are in the baseline's final 20 but not in the arm's: <= 1. Only
       config.yaml mediation_test.development_variants are read; a held-out variant is never opened.

Run from the project root:
    .venv\\Scripts\\python.exe -m scripts.fvb_eval --key data/fresh_validation_b_key.json --baseline B.json --A A.json
    --C C.json [--dev-baseline DB.json --dev-A DA.json --dev-C DC.json]
"""

import argparse
import hashlib
import json
import statistics
import sys
from pathlib import Path

from src.config import load_config, project_path
from src.rag_v3_steps import article_id_of

FINAL_TOP = 20
SEEDS = 10
R1_MIN_GAIN = 2
R1B_MIN_GAINS = 2
R2_MAX_LOST = 1
R2_MAX_MEDIAN_WORSE = 3
R3_MAX_RISE = 0.30
R3_MAX_DECOY_ITEMS = 1
R4_MAX_RISE = 0.50
R5_MAX_LOST = 1


# ---------- loading ----------

def load_arm(frozen_path: str) -> dict:
    """{"cases": {id: final passages}, "stages": {id: stage dict}, "wall_seconds": {id: stage-file seconds or None},
    "seconds": {id: LLM seconds from the logs}} of one frozen file.
    Raises ValueError if the frozen file differs from its manifest or a stage file is missing."""
    path = project_path(frozen_path)
    manifest = json.loads(path.with_name(f"{path.stem}_manifest.json").read_text(encoding="utf-8"))
    sha = hashlib.sha256(path.read_bytes()).hexdigest()
    if sha != manifest["sha256"]:
        raise ValueError(f"{path} differs from its manifest: {sha} != {manifest['sha256']}")
    cases = {cid: c["passages"] for cid, c in json.loads(path.read_text(encoding="utf-8"))["cases"].items()}
    stages_dir = project_path(manifest["stages_dir"])
    stages = {}
    for cid in cases:
        stage_file = stages_dir / f"{cid}.json"
        if not stage_file.exists():
            raise ValueError(f"stage file missing: {stage_file}")
        stages[cid] = json.loads(stage_file.read_text(encoding="utf-8"))
    return {"cases": cases, "stages": stages, "wall_seconds": {cid: stages[cid].get("seconds") for cid in cases},
            "seconds": llm_seconds(stages_dir / "logs", cases)}


def llm_seconds(log_dir: Path, case_ids) -> dict[str, float]:
    """{case id: sum of duration_seconds of its LLM calls} from the freeze logs."""
    seconds = {cid: 0.0 for cid in case_ids}
    for log in sorted(log_dir.glob("*.jsonl")):
        for line in log.read_text(encoding="utf-8").splitlines():
            if line.strip():
                record = json.loads(line)
                if record["case_id"] in seconds:
                    seconds[record["case_id"]] += record["duration_seconds"]
    return seconds


def dev_targets(config: dict) -> dict[str, list[str]]:
    """{dev variant id: accepted target ids (accepted_target_ids, else [target_passage_id])}, read only from the
    development variants' variant.json."""
    test = config["mediation_test"]
    held_out = {i for group in test["held_out_variants"].values() for i in group}
    ids = test["development_variants"]
    if set(ids) & held_out:
        raise ValueError("a development variant id is also a held-out id")
    targets = {}
    for vid in ids:
        variant = json.loads((project_path(config["paths"]["cases"]) / vid / "variant.json").read_text(encoding="utf-8"))
        targets[vid] = variant.get("accepted_target_ids") or [variant["target_passage_id"]]   # as src/mediation_test
    return targets


# ---------- per item ----------

def final_rank(passages: list[dict], targets: list[str]) -> int | None:
    """Best rank of any target in the final 20, None if absent."""
    ranks = [p["rank"] for p in passages[:FINAL_TOP] if p["passage_id"] in targets]
    return min(ranks) if ranks else None


def routed_articles(stage: dict) -> set[str]:
    return {r["article_id"] for step in stage["S2"]["per_step"].values() for r in step.get("routes") or []}


def target_routed(stage: dict, targets: list[str]) -> bool:
    return bool({article_id_of(t) for t in targets} & routed_articles(stage))


def seed_articles(stage: dict) -> set[str]:
    s4 = stage["S4"]
    return {article_id_of(p["passage_id"]) for p in (s4.get("fused") or s4["passages"])[:SEEDS]}


def item_rows(arm: dict, targets: dict[str, list[str]]) -> dict[str, dict]:
    """{id: {"routed", "rank"}} for the items with a target."""
    return {cid: {"routed": target_routed(arm["stages"][cid], t), "rank": final_rank(arm["cases"][cid], t)}
            for cid, t in targets.items()}


# ---------- rules ----------

def rule(passed: bool, numbers: str) -> dict:
    return {"pass": passed, "numbers": numbers}


def fb_targets(key: dict) -> dict[str, list[str]]:
    return {cid: [item["target_passage_id"]] for cid, item in key.items() if item["target_passage_id"]}


def evaluate(key: dict, base: dict, arm: dict, dev=None) -> dict:
    """The rules for one arm. dev = (dev targets, dev baseline, dev arm) or None."""
    targets = fb_targets(key)
    b_rows, a_rows = item_rows(base, targets), item_rows(arm, targets)
    found_b = {c for c, r in b_rows.items() if r["rank"]}
    found_a = {c for c, r in a_rows.items() if r["rank"]}
    out = {}

    out["R1"] = rule(len(found_a) >= len(found_b) + R1_MIN_GAIN,
                     f"arm {len(found_a)}/{len(targets)} vs baseline {len(found_b)}/{len(targets)} "
                     f"(needs >= baseline + {R1_MIN_GAIN})")

    s_items = sorted(c for c in targets if key[c]["shape"] in ("S1", "S2"))
    gains = sorted((found_a - found_b) & set(s_items))
    out["R1b"] = rule(len(gains) >= R1B_MIN_GAINS,
                      f"gains among {','.join(s_items)}: {len(gains)} {gains} (needs >= {R1B_MIN_GAINS})")

    lost = sorted(found_b - found_a)
    both = sorted(found_a & found_b)
    if both:
        med_b = statistics.median(b_rows[c]["rank"] for c in both)
        med_a = statistics.median(a_rows[c]["rank"] for c in both)
        median_ok, median_text = med_a - med_b <= R2_MAX_MEDIAN_WORSE, f"median rank of {len(both)} found by both: " \
                                                                       f"arm {med_a} vs baseline {med_b}"
    else:
        median_ok, median_text = True, "no target found by both (median part not applicable)"
    out["R2"] = rule(len(lost) <= R2_MAX_LOST and median_ok,
                     f"lost {len(lost)} {lost} (<= {R2_MAX_LOST}); {median_text} (<= {R2_MAX_MEDIAN_WORSE} worse)")

    ids = sorted(base["cases"])
    mean_b = statistics.mean(len(routed_articles(base["stages"][c])) for c in ids)
    mean_a = statistics.mean(len(routed_articles(arm["stages"][c])) for c in sorted(arm["cases"]))
    rise = (mean_a / mean_b - 1) if mean_b else (0.0 if mean_a == 0 else float("inf"))
    decoy_items = sorted(c for c, item in key.items() if item.get("decoy_articles"))
    with_decoy = sorted(c for c in decoy_items if seed_articles(arm["stages"][c]) & set(key[c]["decoy_articles"]))
    out["R3"] = rule(rise <= R3_MAX_RISE and len(with_decoy) <= R3_MAX_DECOY_ITEMS,
                     f"mean routed articles per case: arm {mean_a:.2f} vs baseline {mean_b:.2f} "
                     f"(rise {rise:+.0%}, <= +{R3_MAX_RISE:.0%}); decoy in top-{SEEDS} seeds: {len(with_decoy)} "
                     f"{with_decoy} of {decoy_items} (<= {R3_MAX_DECOY_ITEMS})")

    model_b, model_a = statistics.mean(base["seconds"].values()), statistics.mean(arm["seconds"].values())
    model_line = f"model time only (LLM calls, logs): arm {model_a:.1f} vs baseline {model_b:.1f} seconds per case"
    walls = list(base["wall_seconds"].values()) + list(arm["wall_seconds"].values())
    if any(s is None for s in walls):
        out["R4"] = {"pass": None, "numbers": "NOT EVALUATED (a stage file has no \"seconds\": frozen before the "
                                              "timing change)", "note": model_line}
    else:
        wall_b = statistics.mean(base["wall_seconds"].values())
        wall_a = statistics.mean(arm["wall_seconds"].values())
        out["R4"] = rule(wall_a <= wall_b * (1 + R4_MAX_RISE),
                         f"mean wall seconds per case (stage files): arm {wall_a:.1f} vs baseline {wall_b:.1f} "
                         f"(<= +{R4_MAX_RISE:.0%})") | {"note": model_line}

    if dev is None:
        out["R5"] = {"pass": None, "numbers": "NOT EVALUATED (no dev frozen files given)"}
    else:
        targets_dev, dev_base, dev_arm = dev
        lost_dev = sorted(v for v, t in targets_dev.items()
                          if final_rank(dev_base["cases"][v], t) and not final_rank(dev_arm["cases"][v], t))
        out["R5"] = rule(len(lost_dev) <= R5_MAX_LOST,
                         f"dev targets in baseline's final {FINAL_TOP} but not in arm's: {len(lost_dev)} {lost_dev} "
                         f"(<= {R5_MAX_LOST})")
    return out


# ---------- output ----------

def cell(row: dict) -> str:
    return f"{'yes' if row['routed'] else 'no':<4}{row['rank'] if row['rank'] else 'no':<4}"


def items_table(targets: dict[str, list[str]], arms: dict[str, dict]) -> list[str]:
    rows = {name: item_rows(arm, targets) for name, arm in arms.items()}
    head = "item    " + "".join(f"{name + ' routed/rank':<22}" for name in arms)
    return [head] + [f"{cid:<8}" + "".join(f"{cell(rows[name][cid]):<22}" for name in arms) for cid in targets]


def report(key: dict, arms: dict[str, dict], dev: dict | None = None) -> str:
    """The printed report. arms: {"baseline", "A", "C"}; dev: {"targets", "baseline", "A", "C"} or None."""
    lines = ["FV-B arms (read-only; this script does not decide adoption)", "",
             "Per item (target routed in S2? / final rank in the final 20, 'no' = absent):"]
    lines += items_table(fb_targets(key), arms)
    if dev:
        lines += ["", "Dev variants (accepted target ids):"]
        lines += items_table(dev["targets"], {n: dev[n] for n in ("baseline", "A", "C")})
    for name in ("A", "C"):
        dev_input = (dev["targets"], dev["baseline"], dev[name]) if dev else None
        lines += ["", f"Arm {name} vs baseline:"]
        for rule_id, r in evaluate(key, arms["baseline"], arms[name], dev_input).items():
            verdict = "n/a " if r["pass"] is None else ("PASS" if r["pass"] else "FAIL")
            lines.append(f"  {rule_id:<4}{verdict}  {r['numbers']}")
            if r.get("note"):
                lines.append(f"            {r['note']}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Read-only rule check of the FV-B arms.")
    parser.add_argument("--key", default="data/fresh_validation_b_key.json")
    for name in ("baseline", "A", "C"):
        parser.add_argument(f"--{name}", required=True, help=f"frozen SR file of the {name} arm (FB01-FB14)")
        parser.add_argument(f"--dev-{name}", help=f"frozen SR file of the {name} arm (8 dev variants)")
    args = parser.parse_args(argv)
    dev_files = [args.dev_baseline, args.dev_A, args.dev_C]
    if any(dev_files) and not all(dev_files):
        sys.exit("give all three --dev-* files or none")
    try:
        key = json.loads(project_path(args.key).read_text(encoding="utf-8"))
        arms = {"baseline": load_arm(args.baseline), "A": load_arm(args.A), "C": load_arm(args.C)}
        dev = None
        if all(dev_files):
            dev = {"targets": dev_targets(load_config()), "baseline": load_arm(args.dev_baseline),
                   "A": load_arm(args.dev_A), "C": load_arm(args.dev_C)}
    except (ValueError, FileNotFoundError, KeyError) as e:
        sys.exit(f"Not evaluated: {e}")
    print(report(key, arms, dev))


if __name__ == "__main__":
    main()
