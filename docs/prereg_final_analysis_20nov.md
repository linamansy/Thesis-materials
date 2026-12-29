# Analysis plan of the final run (FROZEN, 21 Nov 2026)

Status: **FROZEN** on 21 Nov 2026 (Lina: "Yes, freeze it", after the judge check of section 4). Hashes in config.yaml
`final_run.evaluation.prereg_sha256` and `judge_prompt_sha256`. Frozen before the full run: no full-run output exists.
Judge check result (smoke_final, 01.1): C1 not present, C2 and C3 present ("Provide GDPR privacy information"); Lina
judged all 3 right; the prompt was not changed. REAL RUN rule: a model is called only on a prompt that starts with
"REAL RUN".

## 1. Data

- 27 descriptions of `data/final_cases` (key frozen, FIX_LOG M52): 13 plain PMo bases + 14 variants (base + one
  sentence that triggers a law's main rule; `expected_step` in key.json). Data audit passed (FIX_LOG M54).
- Conditions C1 / C2 / C3 (only the knowledge block differs; J2 frozen file `4f550e1d...`; split mediation), generator
  BPMNGen's OpenAI class with gpt-6-luna, one generation per case and condition (no retry), 3 runs
  `final_rep1..3`. Unit of analysis: the case; the 3 runs are averaged per case and condition.

## 2. Measures

- **target_step_present** (variants only): does the generated model have a task that performs the variant's
  expected step? Decided by the judge (section 3), 1 / 0. A model that is neither valid nor rescued scores 0.
- **f1** and **behavioural similarity** against the reference model, exactly as Study 1 (`src/evaluate.py`, label
  matching at 0.75, rescue of the diagram section only). The variant references are the base reference with the
  added task renamed to the expected step (PROVISIONAL).
- Beside them, as in Study 1: validity, precision, recall, extra and knowledge-traceable tasks, and the silver columns
  (gpt-oss-120b silver on the 64 frozen pairs; provisional, never gold).
- **target_step_present_embedding**: the old label matcher (best similarity to the expected step >= 0.75), reported
  beside the judge so the judge is never the only evidence.

## 3. The judge

`src/agents/target_step_judge.py`, prompt `prompts/target_step_judge.txt`, gpt-oss-120b on Groq, temperature 0 (the
silver model; not the generator, not a mediation agent). It sees only the task names of one model and the expected
step; never the condition, the knowledge block, the description or the reference. Code check: "present" counts only if
the named task is one of the model's tasks; otherwise it is recorded as false ("task not in model") and counted.

## 4. Judge check (before freezing)

1. The judge runs on the smoke run (`smoke_final`: variant 01.1 in C1, C2, C3).
2. Lina reads each answer with the task list and says right or wrong.
3. Any wrong answer: the prompt may be changed (general wording only, no case words) and the check repeated.
   Then the prompt and this plan are frozen. No change after any full-run output.
4. After the full run: Lina checks a random sample of 20 judge answers (seed 42, over all runs and conditions);
   agreement is reported. The judge result stands as computed (no re-scoring).

## 5. Tests (decided before any output)

- **Primary, Holm over 4 two-sided Wilcoxon signed-rank tests (alpha 0.05):** target_step_present (14 variants)
  C3 vs C1 and C3 vs C2; f1 (27 cases) C3 vs C1 and C3 vs C2. Effect sizes: median paired difference with bootstrap
  95% CI (10,000 resamples, seed 42) and rank-biserial. Friedman per metric reported. C2 vs C1: effect sizes only.
- **Over-application (bases only, uncorrected):** n_extra_knowledge_traceable C3 vs C2, Wilcoxon; the silver
  n_unjustified_knowledge_additions beside it (effect size only).
- **Secondary (effect sizes only, no p-values):** behavioural similarity, validity, precision, recall,
  target_step_present_embedding, requirement_coverage, precision_adjusted.
- Reported per condition: target step present (count of 14 x 3), valid and rescued counts, failure types, judge
  "task not in model" and "no usable model" counts.
- Statistics code: `src/statistics.py` building blocks, unchanged (the same zero handling and rounding as Study 1).

## 6. Order

Silver (REAL RUN, Groq) -> judge check on the smoke run (REAL RUN, Groq) -> freeze this plan and the judge prompt ->
full run (3 repetitions x C1, C2, C3) -> judge on the three runs (REAL RUN) -> `python -m src.evaluate_final`.
