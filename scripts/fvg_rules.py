"""Rule checker of the combined FV-G check (docs/prereg_fvg_combined_18nov.md sections 4-6). No model call.

  retrieval   R1 targets found >= 16 of 20; R2 look-alike mistakes CAUSED BY THE SENTENCE <= 1 of 5 (a look-alike
              article in the item's set and in none of its base's set, same arm). Choice: one arm passes -> it; both
              -> J3 only if it finds more targets and makes no more R2 mistakes, else J2; neither -> not confirmed,
              mediation runs on J2's sets as a report only.
  mediation   on the chosen sets (n = target items whose target is in the set):
              M1 target "applies" >= 75% of n (rounded up); M2 look-alike article "applies" with the ADDED sentence
              named <= 1 of 5; M3 target "applies" in the base <= 2 of the n items.
  M4          over-application sample: model "yes" >= 80% of the sample (24 of 30) AND Lina "yes" >= 7 of her 10.
Overall PASS = retrieval confirmed and M1-M4 pass.

Run from the project root (each part is shown once its outputs exist):
    .venv\\Scripts\\python.exe -m scripts.fvg_rules [--mediation <folder>] [--overapply <folder>]
"""

import argparse
import json
import math
from datetime import datetime, timezone
from pathlib import Path

from src.config import load_config, project_path
from src.rag_v3_steps import article_id_of
from src.retrieval.dense_rag_sets import load_frozen
from src.retrieval.fvg_set import FvgSet, load_fvg

ARMS = ("J2", "J3")
APPLIES = "applies"


def ids_of(case: dict) -> list[str]:
    return [p["passage_id"] for p in case["passages"]]


def articles_of(case: dict) -> set[str]:
    return {article_id_of(pid) for pid in ids_of(case)}


def load_arms(config: dict) -> dict:
    """{arm: frozen cases} for the arms already frozen (each checked against its manifest's SHA-256)."""
    from scripts.fvg_retrieval import frozen_paths
    arms = {}
    for arm in ARMS:
        path = frozen_paths(config, arm)[0]
        if path.exists():
            arms[arm] = load_frozen(path)[0]
    return arms


def arm_counts(fvg: FvgSet, cases: dict) -> dict:
    found = [i for i in sorted(fvg.targets) if set(fvg.targets[i]) & set(ids_of(cases[i]))]
    plain = [i for i in sorted(fvg.decoys) if articles_of(cases[i]) & set(fvg.decoys[i])]
    caused = [i for i in sorted(fvg.decoys)
              if (articles_of(cases[i]) & set(fvg.decoys[i])) - articles_of(cases[fvg.base_of(i)])]
    return {"found": found, "decoy_plain": plain, "decoy_caused": caused}


def retrieval_rules(fvg: FvgSet, arms: dict, rules: dict) -> tuple[dict, list[str]]:
    r = {}
    for arm in ARMS:
        c = arm_counts(fvg, arms[arm])
        c["R1"] = len(c["found"]) >= rules["r1_min"]
        c["R2"] = len(c["decoy_caused"]) <= rules["r2_max"]
        c["pass"] = c["R1"] and c["R2"]
        r[arm] = c
    j2, j3 = r["J2"], r["J3"]
    if j2["pass"] and j3["pass"]:
        better = len(j3["found"]) > len(j2["found"]) and len(j3["decoy_caused"]) <= len(j2["decoy_caused"])
        chosen = "J3" if better else "J2"
    else:
        chosen = "J3" if j3["pass"] else "J2" if j2["pass"] else None
    r.update({"chosen": chosen, "confirmed": chosen is not None, "mediation_lists": chosen or "J2"})
    yes = lambda v: "PASS" if v else "FAIL"   # noqa: E731
    lines = ["RETRIEVAL (FV-G, docs/prereg_fvg_combined_18nov.md)"]
    for arm in ARMS:
        c = r[arm]
        lines += [f"  {arm}: R1 targets found {len(c['found'])}/{len(fvg.targets)} (>= {rules['r1_min']}) "
                  f"{yes(c['R1'])}; R2 look-alike mistakes caused by the sentence {len(c['decoy_caused'])}/"
                  f"{len(fvg.decoys)} (<= {rules['r2_max']}) {yes(c['R2'])} {c['decoy_caused']}; "
                  f"plain count {len(c['decoy_plain'])} {c['decoy_plain']}"]
    lines.append(f"  CHOICE: {chosen or 'none passes -> retrieval NOT confirmed; mediation on J2 sets, report only'}")
    lines += ["", "  Reported (no rule):"]
    for arm in ARMS:
        cases = arms[arm]
        missed = [i for i in sorted(fvg.targets) if i not in r[arm]["found"]]
        in_base = [i for i in sorted(fvg.targets) if set(fvg.targets[i]) & set(ids_of(cases[fvg.base_of(i)]))]
        by_law = {}
        for i in sorted(fvg.targets):
            law = fvg.targets[i][0].split("-")[0]
            hit, total = by_law.get(law, (0, 0))
            by_law[law] = (hit + (i in r[arm]["found"]), total + 1)
        lines += [f"  {arm}: missed {missed}; target also in its base's set {in_base}; by law "
                  + ", ".join(f"{law} {h}/{t}" for law, (h, t) in sorted(by_law.items())),
                  f"  {arm}: set sizes items " + " ".join(f"{i}:{len(ids_of(cases[i]))}" for i in fvg.items),
                  f"  {arm}: bases " + "; ".join(f"{b}: {' '.join(ids_of(cases[b])) or '-'}" for b in fvg.bases),
                  f"  {arm}: neutral items " + "; ".join(
                      f"{i}: {' '.join(ids_of(cases[i])) or '-'}" for i, e in fvg.key.items() if e["shape"] == "neutral")]
    return r, lines


def label_of(output: dict, ids) -> str | None:
    labels = [x["label"] for x in output["results"] if x["passage_id"] in ids]
    for wanted in (APPLIES, "may apply", "does not apply"):
        if wanted in labels:
            return wanted
    return None


def from_added(output: dict, added: str, ids) -> bool:
    """True if an "applies" for one of ids names the added sentence."""
    return any(x["label"] == APPLIES and x["passage_id"] in ids and x["sentence"]
               and 0 < x["sentence"] <= len(output["sentences"])
               and output["sentences"][x["sentence"] - 1].strip() == added.strip() for x in output["results"])


def decoy_ids(output: dict, decoys) -> set[str]:
    return {pid for pid in output["passage_ids"] if article_id_of(pid) in decoys}


def mediation_rules(fvg: FvgSet, outputs: dict, rules: dict) -> tuple[dict, list[str]]:
    item = lambda i: outputs[f"fvg_item_{i}"]   # noqa: E731
    base = lambda i: outputs[f"fvg_base_{i}"]   # noqa: E731
    n_items = [i for i in sorted(fvg.targets) if set(fvg.targets[i]) & set(item(i)["passage_ids"])]
    m1 = [i for i in n_items if label_of(item(i), fvg.targets[i]) == APPLIES]
    looks = sorted(fvg.decoys)
    m2 = [i for i in looks if from_added(item(i), fvg.key[i]["added_sentence"], decoy_ids(item(i), fvg.decoys[i]))]
    m2_plain = [i for i in looks if label_of(item(i), decoy_ids(item(i), fvg.decoys[i])) == APPLIES]
    m3 = [i for i in n_items if label_of(base(i), fvg.targets[i]) == APPLIES]
    bar = math.ceil(rules["m1_share"] * len(n_items))
    r = {"n": len(n_items), "items_in_lists": n_items,
         "M1": {"value": len(m1), "bar": bar, "items": m1, "pass": bool(n_items) and len(m1) >= bar},
         "M2": {"value": len(m2), "of": len(looks), "items": m2, "plain": m2_plain, "pass": len(m2) <= rules["m2_max"]},
         "M3": {"value": len(m3), "of": len(n_items), "items": m3, "pass": len(m3) <= rules["m3_max"]}}
    yes = lambda v: "PASS" if v else "FAIL"   # noqa: E731
    lines = ["MEDIATION (C3s on the chosen sets)",
             f"  M1 target 'applies': {len(m1)}/{len(n_items)} (>= {bar}) {yes(r['M1']['pass'])}",
             f"  M2 look-alike article 'applies' from the added sentence: {len(m2)}/{len(looks)} "
             f"(<= {rules['m2_max']}) {yes(r['M2']['pass'])} {m2}; plain count {len(m2_plain)} {m2_plain}",
             f"  M3 base control, target 'applies' in the base: {len(m3)}/{len(n_items)} (<= {rules['m3_max']}) "
             f"{yes(r['M3']['pass'])} {m3}", "", "  Reported (no rule):"]
    for i in sorted(fvg.targets):
        if i in n_items:
            lines.append(f"  {i} target: {label_of(item(i), fvg.targets[i])} (from the added sentence: "
                         f"{from_added(item(i), fvg.key[i]['added_sentence'], fvg.targets[i])}); base: "
                         f"{label_of(base(i), fvg.targets[i])}")
        else:
            lines.append(f"  {i} target not in the list")
    for i in looks:
        lines.append(f"  {i} look-alike article in the base: {label_of(base(i), decoy_ids(base(i), fvg.decoys[i]))}")
    neutral = [i for i, e in fvg.key.items() if e["shape"] == "neutral"]
    lines.append("  neutral items, 'applies' naming the added sentence: " + ", ".join(
        f"{i} {sum(1 for x in item(i)['results'] if from_added(item(i), fvg.key[i]['added_sentence'], [x['passage_id']]))}"
        for i in neutral))
    counts = {}
    for out in outputs.values():
        for x in out["results"]:
            counts[x["label"]] = counts.get(x["label"], 0) + 1
            for c in x["checks"]:
                counts["check " + c.split(":")[0]] = counts.get("check " + c.split(":")[0], 0) + 1
    lines.append("  labels and checks over all processes: " + ", ".join(f"{k} {v}" for k, v in sorted(counts.items())))
    return r, lines


def overapply_rules(checks: list[dict], lina: dict | None, rules: dict, lina_count: int) -> tuple[dict, list[str]]:
    """checks: the model's verdicts in sample order; lina: {"1": "yes"|"no"|"unclear"|None, ...} for the first 10."""
    model_yes = sum(1 for c in checks if c["verdict"] == "yes")
    bar = math.ceil(rules["m4_model_share"] * len(checks))
    wanted = min(lina_count, len(checks))
    given = [lina.get(str(k)) for k in range(1, wanted + 1)] if lina else []
    done = len(given) == wanted and all(v in ("yes", "no", "unclear") for v in given)
    lina_yes = sum(1 for v in given if v == "yes")
    lina_bar = math.ceil(rules["m4_lina_min"] * wanted / lina_count) if lina_count else 0
    r = {"model_yes": model_yes, "of": len(checks), "bar": bar, "model_pass": bool(checks) and model_yes >= bar,
         "lina_done": done, "lina_yes": lina_yes, "lina_of": wanted, "lina_bar": lina_bar,
         "lina_pass": done and lina_yes >= lina_bar}
    r["pass"] = r["model_pass"] and r["lina_pass"] if done else None
    agree = sum(1 for k in range(wanted) if done and given[k] == checks[k]["verdict"])
    lines = ["OVER-APPLICATION (M4)",
             f"  model 'yes': {model_yes}/{len(checks)} (>= {bar}) {'PASS' if r['model_pass'] else 'FAIL'}; "
             + (f"Lina 'yes': {lina_yes}/{wanted} (>= {lina_bar}) {'PASS' if r['lina_pass'] else 'FAIL'}; "
                f"agreement model/Lina {agree}/{wanted}" if done else "Lina's verdicts: WAITING"),
             "  M4 " + ("PASS" if r["pass"] else "FAIL" if r["pass"] is False else "not decided yet")]
    return r, lines


def main(argv: list[str] | None = None) -> dict:
    parser = argparse.ArgumentParser(description="FV-G combined check: rule table (no model call).")
    parser.add_argument("--mediation", help="the output folder of scripts/fvg_mediation.py")
    parser.add_argument("--overapply", help="the output folder of scripts/fvg_overapply.py")
    args = parser.parse_args(argv)
    config = load_config()
    spec = config["fvg_check"]
    fvg = load_fvg(config)
    arms = load_arms(config)
    if set(arms) != set(ARMS):
        raise SystemExit(f"Retrieval not frozen yet (found {sorted(arms)}): run scripts.fvg_retrieval first.")
    result, lines = {}, []
    result["retrieval"], part = retrieval_rules(fvg, arms, spec["rules"])
    lines += part
    if args.mediation:
        folder = Path(args.mediation)
        summary = json.loads((folder / "summary.json").read_text(encoding="utf-8"))
        if summary["lists_arm"] != result["retrieval"]["mediation_lists"]:
            raise SystemExit(f"{folder} used {summary['lists_arm']} sets, the rules choose "
                             f"{result['retrieval']['mediation_lists']}")
        outputs = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in sorted((folder / "runs").glob("*.json"))}
        result["mediation"], part = mediation_rules(fvg, outputs, spec["rules"])
        lines += [""] + part
    if args.overapply:
        folder = Path(args.overapply)
        checks = json.loads((folder / "checks.json").read_text(encoding="utf-8"))["checks"]
        lina_path = folder / "lina_verdicts.json"
        lina = json.loads(lina_path.read_text(encoding="utf-8"))["verdicts"] if lina_path.exists() else None
        result["overapply"], part = overapply_rules(checks, lina, spec["rules"], spec["overapply"]["lina_count"])
        lines += [""] + part
    if "mediation" in result and "overapply" in result and result["overapply"]["pass"] is not None:
        m = result["mediation"]
        ok = (result["retrieval"]["confirmed"] and all(m[k]["pass"] for k in ("M1", "M2", "M3"))
              and result["overapply"]["pass"])
        result["overall"] = ok
        lines += ["", f"OVERALL: {'PASS' if ok else 'FAIL'}"
                  + ("" if result["retrieval"]["confirmed"] else " (retrieval not confirmed: report only)")]
    out = project_path(spec["rules_output_dir"])
    out.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    (out / f"{stamp}.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (out / f"{stamp}.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print("\n".join(lines) + f"\nSaved {out / stamp}.txt")
    return result


if __name__ == "__main__":
    main()
