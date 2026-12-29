# Exploratory RQ2 and RQ3 analyses of the final run (22 Nov 2026)

Status: **EXPLORATORY, added after the final results were seen** (FIX_LOG M64). Not in the frozen plan
(docs/prereg_final_analysis_20nov.md); its results stay primary and unchanged. No model call.

## RQ2: does the effect of mediation change with process complexity?

- Complexity per case: `ref_flow_nodes` and `ref_cfc` of the case's reference model, as stored in
  `results/final/final_evaluation.csv` (config.yaml `statistics.complexity_measures`, the Study 1 measures).
- Effect per case: the mean over the 3 runs of C3 minus C1 and of C3 minus C2 on
  `target_step_present` (14 variants), `f1` (27 cases) and, once it exists, `base_f1` (27 cases,
  docs/explore_base_process_22nov.md).
- Test: Spearman correlation between each complexity measure and each effect (`src.statistics.spearman`, as Study
  1). Uncorrected p; read as a trend only (13-14 or 27 cases).

## RQ3: does C3's applicability label agree with the silver label on the final run?

- Pairs: every (case, retrieved paragraph) that C3's mediation labelled in `final_rep1..3`
  (`results/runs/<run>/C3/mediation/<case>.json`) against the final silver
  (`data/silver_final/silver_reference_final.json`, gpt-oss-120b, 64 pairs; provisional, never gold).
- Labels: C3 "applies" = silver "applicable"; "may apply" = "indeterminate"; "does not apply" = "not_applicable".
- Reported per run and over all 3 runs: pairs, accuracy, Cohen's kappa, confusion matrix (rows silver, columns C3);
  and the same split by kind of pair: the variant's target paragraph (key.json `accepted_target_ids`), other
  paragraphs of variants, paragraphs of bases. Plus the list of base pairs with both labels.
- Read as AGREEMENT WITH A STRONGER MODEL, not correctness (as in Study 1, `src/rq3_agreement.py`).
- The rest of RQ3 (applicability on FV-G..FV-J, the data audit M54, requirement faithfulness M48-M50) is already
  measured; the thesis points to those pre-registered checks.

## Score 1: F1 that counts a correct legal step

- Why: each variant reference holds the expected step as one task named like key.json `expected_step`; the label
  matcher rarely accepts the generator's wording (1-3 of 42 models vs the judge's 10-34), so a model with the step
  gets one extra and one missing task.
- Rule (`src/evaluate_step_f1.py`): bases unchanged (plain F1). Variants: the expected-step task is taken out of the
  matching; if the judge said "present", the task it named counts as that match (+1) and the other tasks are matched
  to the rest of the reference; otherwise the expected step is missing. Same scored model as the main evaluation.
- Reported beside the frozen F1 (all 27, bases, variants), with C3 vs C1, C3 vs C2, C2 vs C1 effect sizes and an
  uncorrected Wilcoxon p. Relies on the judge; Lina's 20-answer check applies to it.

## Coverage of the reference process (meaning-based, added steps ignored)

- Question (Lina): how close is each condition to the reference process, ignoring every step it added? The label
  matcher (0.75) undercounts in every condition (e.g. "Get 3 offers from logistic companies" vs "Invite three
  logistics companies to make offers" = 0.70, counted missing), so a meaning-based check is used.
- Judge (`prompts/reference_coverage_judge.txt`; gpt-oss-120b on Groq, temperature 0, the target-step judge's
  model): sees ONLY the numbered steps of the case's BASE reference model and the numbered task names of one
  generated model (never the condition, knowledge block or description). For every reference step it names the
  task that performs it (same action for the same purpose, also in other words or as part of a broader task), or
  none. One task may cover several reference steps (a merged task). One call per model; a model that is neither valid
  nor rescued gets no call and covers 0.
- Code check: a task number outside the list, or a step not answered, counts as not covered and is counted.
- Score: `coverage` = covered reference steps / reference steps, for all 27 cases (variants against their base
  reference, so the legal step is not part of it). Mean of case means per condition (all, bases, variants);
  C3 vs C1, C3 vs C2, C2 vs C1: median paired difference, bootstrap CI, rank-biserial, uncorrected Wilcoxon p.
  Also added to RQ2 as an effect.
- Check: Lina checks 20 step decisions (seed 42, over all runs and conditions); agreement is reported; the result
  stands as computed.
- **Change of judge (22 Nov 2026, FIX_LOG M65):** the Groq run reached Groq's free daily token limit after about 10
  records and then got about one call through every 7-8 minutes (about 22 hours for 243 diagrams). Lina stopped it
  after 63 records and asked Claude (claude-opus-5-5, the Claude Code session) to make the decisions itself.
  Claude saw the same two numbered lists and used the same rule (`scripts/final_coverage_claude.py`; decisions in
  `results/final/coverage_claude/claude_answers.txt`). Difference: Claude was not blind to the condition (the list
  is labelled by run, condition and case). The 63 finished Groq records are kept and compared:
  `results/final/coverage_claude/agreement_with_groq.json`.

## RQ2 on the extra study and pooled (EXPLORATORY, added 27 Nov 2026; FIX_LOG M78)

Status: **EXPLORATORY, added after the results of both studies were seen** (Lina, 27 Nov 2026). These rules are
written before any output of this analysis exists. No model call. The final-study RQ2 above (M65) stays unchanged.

- **Extra study alone** (`THESIS_STUDY=other_areas`, `results/other_areas`, runs other_rep1..3; 15 cases = 10 bases
  + 5 variants, FIX_LOG M71). Complexity per case: `ref_flow_nodes` and `ref_cfc` from
  `results/other_areas/final_evaluation.csv`. Effect per case: the mean over the 3 runs of C3 minus C1 and of C3
  minus C2 on `f1` (15 cases) and `coverage` (15 cases; `results/other_areas/extra/coverage_evaluation.csv`, judged
  by Claude, FIX_LOG M77). Not computed: `target_step_present` (only 5 variants) and `base_f1` (the Groq legal-task
  classifier was not run for this study).
- **Pooled** (final study 27 cases + extra study 15 cases = 42 cases): each case's effects are computed within its
  own study exactly as above (the final study's from `results/final/final_evaluation.csv` and
  `results/final/extra/coverage_evaluation.csv`), then the two case lists are put together; same complexity measures,
  same effects (`f1`, `coverage`). It mixes two case sets (different domains and references; coverage judged by
  Claude in both), so it is read as a trend only.
- **Test:** Spearman correlation (`src.statistics.spearman`) of each complexity measure with each effect: 2 x 4 = 8
  per analysis, uncorrected p, read as a trend only. No rule decides anything.
- **Output** (`src/rq2_other_pooled.py`): `results/other_areas/extra/rq2_complexity.csv` and `rq2_case_effects.csv`
  (extra study alone), `results/other_areas/extra/rq2_pooled_complexity.csv` and `rq2_pooled_case_effects.csv`
  (pooled, with a `study` column).
