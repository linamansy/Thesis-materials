"""Tests as reported in the thesis (Section 3.8) for gpt-6-luna.

1. Target step present over all 19 PMo variants that were run (14 from order and purchasing, 5 from other areas):
   C2 vs C1 (RQ1) and C3 vs C2 (RQ2), Holm over these two.
2. Label-matching F1 on the 27 order and purchasing cases: C3 vs C1 and C3 vs C2, Holm over these two.

The analysis plans had named the 14 order and purchasing variants for the target step test; it was extended to all 19
variants after the results were known (docs/final_test_30dec.md).

Reads results/final/final_evaluation.csv and results/other_areas/final_evaluation.csv.
Writes results/final_test/final_test.csv. Run from the repository root: python scripts/final_test_19_variants.py
"""
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

OUT = Path("results/final_test/final_test.csv")


def holm(p):
    order, adjusted, running = np.argsort(p), [0.0] * len(p), 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (len(p) - rank) * p[i]))
        adjusted[i] = running
    return adjusted


def compare(values, metric, cases, pairs, totals=None):
    rows = []
    for a, b in pairs:
        d = (values[a] - values[b]).round(9).to_numpy()
        test = stats.wilcoxon(d, zero_method="wilcox", alternative="two-sided")
        ranks = stats.rankdata(np.abs(d[d != 0]))
        r = (ranks[d[d != 0] > 0].sum() - ranks[d[d != 0] < 0].sum()) / ranks.sum()
        rows.append({"metric": metric, "cases": cases, "comparison": f"{a} vs {b}", "n": len(d),
                     "models_with_step": f"{totals[b]} -> {totals[a]} of {3 * len(d)}" if totals is not None else "",
                     "statistic": test.statistic, "p": test.pvalue, "rank_biserial": r})
    for row, p in zip(rows, holm([x["p"] for x in rows])):
        row["p_holm"] = p
    return rows


final = pd.read_csv("results/final/final_evaluation.csv", dtype={"case_id": str})
other = pd.read_csv("results/other_areas/final_evaluation.csv", dtype={"case_id": str})

variants = pd.concat([final, other])
variants = variants[variants.case_kind == "variant"]
# whole counts (0 to 3 repetitions per variant), so that equal differences are exact ties
counts = variants.pivot_table(index="case_id", columns="condition", values="target_step_present", aggfunc="sum").round().astype(int)
assert len(counts) == 19 and (variants.groupby(["case_id", "condition"]).size() == 3).all()
f1 = final.pivot_table(index="case_id", columns="condition", values="f1", aggfunc="mean")
assert len(f1) == 27

table = pd.DataFrame(
    compare(counts, "target_step_present", "all 19 variants", [("C2", "C1"), ("C3", "C2")], counts.sum())
    + compare(f1, "f1", "27 order and purchasing cases", [("C3", "C1"), ("C3", "C2")]))
OUT.parent.mkdir(parents=True, exist_ok=True)
table.to_csv(OUT, index=False, float_format="%.6g")
print(table.to_string(index=False))
