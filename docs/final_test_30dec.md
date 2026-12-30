# Final tests reported in the thesis (30 Dec 2026)

This note describes the final analysis with gpt-6-luna. It is an amendment to `prereg_final_analysis_20nov.md` and
`prereg_other_areas_25nov.md`, written after the results were known. The two plans are kept as they were frozen.

- **Target step present (RQ1, RQ2):** two-sided Wilcoxon signed-rank tests over all 19 PMo variants that were run, 14 from
  order and purchasing and 5 from other areas; C2 vs. C1 and C3 vs. C2, Holm correction over these two.
- **Label-matching F1:** C3 vs. C1 and C3 vs. C2 on the 27 order and purchasing cases, Holm correction over these two.

**What changed:** the plans had named the 14 order and purchasing variants for the target step test and kept the other
areas separate. The test was extended to all 19 variants. The tests as planned are in
`results/final/final_primary_tests.csv` and `results/other_areas/final_primary_tests.csv`.

Script: `scripts/final_test_19_variants.py`. Result: `results/final_test/final_test.csv`.
