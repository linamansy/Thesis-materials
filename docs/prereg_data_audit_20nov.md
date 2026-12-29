# Data audit of the final dataset (FROZEN, 20 Nov 2026)

Status: **FROZEN** on 20 Nov 2026 (Lina: "ok start", after the rule was stated in chat). The hash is in config.yaml
`final_run.audit.prereg_sha256`. Nothing has been run. REAL RUN rule: a model is called only on a prompt that starts
with "REAL RUN".

## 1. Why

Before any BPMN is generated, show that retrieval (J2) and mediation (the two agents) work on the data of the real
run. If the full run later shows no effect of C3, this audit tells whether retrieval and mediation did their job on
this data, so a null result is not a hidden data or retrieval problem.

## 2. What runs (no generator)

1. `scripts/final_retrieval.py`: J2 once on the 27 descriptions of `data/final_cases` (key frozen), frozen to
   `frozen_dense_final_J2.json`. This SAME file is later read by C2 and C3 of the real run.
2. `scripts/final_audit.py mediation`: OrchestratorS (ApplicabilityAgentS, then RequirementAgentS, word limit 100,
   checks 1-5) on each of the 27 with its own frozen J2 set; gpt-6-luna seed 42; one run.
3. `scripts/final_audit.py rules`: the rule below (no model call) and a review sheet for Lina.

## 3. Rule (decided before any output)

For each of the 14 variants, its accepted ids = `accepted_target_ids` in `data/final_cases/key.json`.

- **Found:** an accepted id is in the variant's J2 set.
- **Applies:** an accepted id is labelled "applies" (final label, after the code checks).
- **A1: found AND applies in at least 12 of the 14 variants.**
- **A2: on the 13 plain bases, no accepted id of any of that base's variants is labelled "applies" (0 allowed).**

PASS = A1 and A2. Reported, no rule: found count, applies count among found, every miss with the step it fails at
(not found / found but "may apply" with its open condition / found but "does not apply"), every "applies" on a base (any
paragraph), the requirement sentence of each target, development vs never-used variants.

## 4. What a result means

- PASS: the real run may start (smoke run first).
- FAIL: no generation. Each miss is read and assigned to one cause, written down before anything is changed: the
  added sentence (data), the target choice (data), retrieval, or mediation. A data cause is fixed in the dataset with a
  new key and the audit runs again on a new frozen retrieval; a method cause is reported and discussed with Lina. No
  rule, prompt or setting is changed after seeing the audit.

## 5. Cost

J2: about 27 x 2 gpt-6-luna calls + embeddings. Mediation: about 27 + 20 calls. No Groq, no generator.
