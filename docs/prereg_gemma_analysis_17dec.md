# Analysis plan of the Gemma study (FROZEN, 17 Dec 2026)

Status: **FROZEN** on 17 Dec 2026 (Lina: "Yes, freeze it"), before any judge, F1, coverage or legal-task output of
the Gemma models. Its SHA-256 (after CRLF -> LF) is in config.yaml `gemma_run.evaluation.prereg_sha256`. No change after freezing; any later change is
a deviation in FIX_LOG with its reason, and both versions' results are kept. REAL RUN rule: a model is called only on
a prompt that starts with "REAL RUN".

**What was seen before this plan (FIX_LOG M92-M94):** validity counts (182 of 243 strictly valid), context-limit
hits (7), mediation label counts (93 "applies", 99 "may apply", 0 "does not apply") and the rejection test (48 of 54
rejected). **Not seen:** any judge answer, target step, F1, coverage or legal-task count of the Gemma models.

## 1. Question

Does the method hold when the whole pipeline runs on an open model? It asks the supervisor's research questions on
Gemma's output: RQ1 C2 vs C1, RQ2 C3 vs C2, RQ2.1 mediation, RQ3 complexity. The study is reported beside the final
study (gpt-6-luna), never pooled with it. The two are compared by direction only, never by raw scores, because
BPMNGen's open-model route differs from its OpenAI route (its own system prompt, temperature 0.3, XML clean-up).

## 2. Data (fixed)

- The 27 final cases (`data/final_cases`, key frozen, M52): 13 plain bases + 14 variants, each variant with its
  expected step.
- Conditions C1 / C2 / C3: the same frozen J2 paragraphs (`4f550e1d...`) as the final study, new C3 blocks from
  Gemma's mediation per repetition. Mediation AND generator = gemma4:26b (digest `001e5daf...`, Ollama 0.40.23),
  BPMNGen's Ollama class. Runs `gemma_rep1..3`, one generation per case and condition, no retry.
- Unit of analysis: the case; the 3 repetitions are averaged per case and condition.
- A model that is neither valid nor rescued (diagram section only, as in the final study) scores 0 on every measure;
  a context-limit hit counts as such a failed model. Nothing is rerun.
- Silver: the final study's silver file (same cases, same frozen paragraphs; it never sees a generated model).
  No new silver call.

## 3. Measures and judges (all unchanged from the final study)

- **target_step_present** (14 variants): target-step judge, frozen prompt (`judge_prompt_sha256` `1bd1fe06...`),
  gpt-oss-120b on Groq, temperature 0; it sees only the model's task names and the expected step.
- **F1 by meaning (F1m)** (27 cases), definition of M87: recall = (reference steps covered + target step present) /
  (reference steps, + 1 on a variant); precision = (tasks that cover a reference step, or are the judged legal
  step) / generated tasks; other legal tasks count as errors. Coverage comes from the reference-coverage judge
  (`prompts/reference_coverage_judge.txt`, gpt-oss-120b on Groq, temperature 0, blind to the condition).
- **Legal tasks per model** (bases): legal-task classifier (`prompts/legal_task_classifier.txt`, gpt-oss-120b on
  Groq), for over-application.
- Beside them, as in the final study: label-matching F1, behavioural similarity, validity (strict and after rescue),
  failure types, coverage, the silver columns.

## 4. Tests (decided before any judge output)

- **Primary: Holm over 4 two-sided Wilcoxon signed-rank tests on case means (alpha 0.05):**
  target_step_present (14 variants) C2 vs C1 (RQ1) and C3 vs C2 (RQ2); F1m (27 cases) C2 vs C1 and C3 vs C2.
  Effect sizes: median paired difference with bootstrap 95% CI (10,000 resamples, seed 42) and rank-biserial.
  Friedman per metric reported. With 14 variants a non-significant result is read as "not shown", not "no effect".
- **Secondary (uncorrected p, effect sizes):** C3 vs C1 on both primary measures; label-matching F1 and behavioural
  similarity, all three pairs; over-application on the 13 bases: legal tasks per model C3 vs C2 and C3 vs C1.
- **Direction check against the final study (descriptive):** target step counts (of 42) per condition; "same
  direction" = C3 > C2 > C1, as in the final study (34 / 23 / 10).
- **RQ2.1 (descriptive):** Gemma's label counts per paragraph (bases and variants apart), targets labelled
  "applies" / "may apply" / "does not apply", agreement with the silver labels (accuracy, Cohen's kappa;
  agreement, not correctness), the rejection test of M94.
- **RQ3 (descriptive):** Spearman between reference complexity (ref_flow_nodes, ref_cfc) and the per-case effects
  (C2-C1, C3-C2) on F1m and coverage, as `src/final_rq2_complexity.py`; uncorrected.
- Reported per condition: usable models, strict valid, valid after rescue, context-limit hits, judge "no usable
  model" and "task not in model" counts.

## 5. Human checks (Lina)

Random samples, seed 42, over all runs and conditions: 10 target-step judge answers, 10 coverage decisions,
10 legal-task decisions. Agreement is reported; the judges' results stand as computed (no re-scoring).

## 6. Order

1. Freeze this plan; add the gemma evaluation keys and a small F1m script (no model call; tests with fakes).
2. REAL RUN: target-step judge on gemma_rep1..3 (126 Groq calls).
3. REAL RUN: legal-task classifier (243 Groq calls).
4. REAL RUN: coverage judge (243 Groq calls; Groq's free daily limit may spread it over several days, resumable).
5. Scoring, no model call: evaluation, F1m, coverage, silver agreement, complexity -> `results/gemma/`.
6. Lina's check sheets (section 5).
