# Pre-registration: extra study "other areas" (FROZEN 25 Nov 2026)

Status: FROZEN 25 Nov 2026 (Lina: "Yes, freeze it"), before any retrieval, mediation or generation on these cases.
Its SHA-256 (after CRLF -> LF) is in config.yaml other_areas_run.audit.prereg_sha256 and
other_areas_run.evaluation.prereg_sha256; the audit and the evaluation refuse to run if this file changes. Background and choices: docs/DRAFT_extra_study_other_areas_25nov.md, FIX_LOG M66-M68.

## 1. Question
Does the final pipeline's result (C3 includes the expected legal step more often than C1 and C2, without adding
legal steps to plain processes) hold on processes from other areas? Same question as the final study; this study
is reported beside it, never pooled with it.

## 2. Data (frozen)
data/other_areas_cases (key.json SHA-256 5860e3ca..., config other_areas_run.key_sha256): 10 plain PMo bases
(02, 07, 08, 09, 20, 23, 29, 47, 48, 49) and 8 variants (02.1, 07.1, 08.1, 09.1, 23.1, 47.1, 48.1, 49.1), each with
one added sentence approved by Lina (docs/extra_variants_review_25nov.md). Targets: GDPR Art 33(1), 22(3), 8(1),
15(1), 9(1); CRD Art 19, 21; ECD Art 5(1). Variant references are PROVISIONAL (PMo reference + one task).

## 3. What is fixed (no change, no tuning on these cases)
Law corpus (the same 5 laws, data/knowledge_study2_corpus), J2 retrieval, split mediation, all prompts, BPMNGen
route A with gpt-6-luna, C1/C2/C3 blocks, target-step judge prompt, silver builder, evaluation code. The only
switch is THESIS_STUDY=other_areas (src/config.py), which changes data, output folders and run ids.

## 4. Order (each step on Lina's "REAL RUN")
1. Retrieval once: `scripts.final_retrieval` -> frozen_dense_other_areas_J2.json.
2. Data audit (`scripts.final_audit`): A1 = variants where an accepted target id is retrieved AND mediation says
   "applies": must be >= 7 of 8. A2 = bases where an accepted target id of that base's variant gets "applies" (the variant's law
   applied without the added sentence): must be 0. Fail -> stop, report, no generation (no fixing on these cases).
3. `run_final --check-only`, smoke on 2 cases, silver (`src.build_silver_final`), then 3 repetitions
   (other_rep1..3; all three conditions of a repetition before the next).
4. Evaluation (`src.evaluate_final` and the judge), same as the final study.

## 5. Analysis (as docs/prereg_final_analysis_20nov.md, applied to this data)
- Primary: target step present (8 variants x 3 repetitions per condition) and F1 (18 cases); C3 vs C1 and C3 vs C2,
  two-sided Wilcoxon signed-rank on case means, Holm over these 4, alpha 0.05.
- With 8 variants the tests have little power. Counts (x/24 per condition) and the direction are reported first;
  a non-significant result is read as "not shown", not as "no effect".
- Secondary and exploratory analyses as in the final study (legal tasks on bases, coverage, step F1, RQ2, RQ3),
  each labelled exploratory where the final study did.
- Human check: Lina checks 10 judge decisions (instead of 20, smaller study).

## 6. Deviations
Any change after freezing is logged in FIX_LOG as a deviation with its reason; results of both versions are kept.
