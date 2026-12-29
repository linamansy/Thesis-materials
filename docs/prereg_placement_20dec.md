# Frozen plan: placement check of the legal tasks (20 Dec 2026)

Status: FROZEN 20 Dec 2026 after Lina's confirmation ("Yes, freeze and build"), before any item was exported
or judged. SHA-256 in config.yaml placement.prereg_sha256 and FIX_LOG M129. Judge = Gemini API with Lina's own key.

## 1. Why
Behavioral similarity (BS) compares only tasks that match the reference, so the added legal tasks never
enter it (audit finding 2; thesis 3.7.3 and 5.1.4). This check asks the missing question: is each legal
task connected to the process, and is it at a sensible point in it?
It is an analysis added after the results and is reported as such (Section 3.8).

## 2. What is judged
- Items: every task that the legal-task classifier marked as legal, in every usable model, in all three
  conditions (C1 too, so the conditions are treated the same).
- Studies now: final study (gpt-6-luna) 241 legal tasks, Gemma study 134 -> 375 items
  (counted from results/final/legal_tasks/final_rep1-3.json and results/gemma/legal_tasks/gemma_rep1-3.json).
  Final: C1 13 bases + 25 variants, C2 25 + 63, C3 28 + 87. Gemma: C1 14 + 24, C2 13 + 33, C3 17 + 33.
- Also judged: the task the target-step judge named in every variant model with the target step present
  (target_step_task in final_evaluation.csv), also when the classifier did not mark it as legal; measure 2
  needs its placement. A task named twice in one model is one item (both lists).
- A task whose name is not found in the model's task labels cannot be placed: it is not sent to the judge,
  counts as not in the right place and is reported.
- Other areas and GRIPL-v2 Part B: their legal-task classifier is still running on Groq. They are judged
  later with exactly these rules, once their classifier has finished.

## 3. Step A: connection check (code, no model call)
For each legal task in the generated model (results/runs/<run>/<condition>/<case>/generated.bpmn):
connected = reachable from a start event AND an end event is reachable from it, over sequence flows and
message flows (same flow reading as BS). Result per task: connected yes/no.

## 4. Step B: placement judge (Gemini API, Lina's own key)
- Judge: Gemini through the project's existing client (GeminiLLM in src/llm/gemini_llm.py, GEMINI_API_KEY in .env, Lina's own
  key, free tier). Model: a fixed version set in config.yaml before freezing (default gemini-3.6-flash, the
  model of the October silver test; its availability is checked first with models.get, which uses no quota).
  Temperature 0, max_tokens 8192, at least 10 s between calls, retries as in llm.gemini_*.
- Gemini is from neither the generator's company (OpenAI) nor the company of the coding aid that helped
  build the pipeline (Anthropic), so the judge is independent from the start.
- One call per batch of 40 items -> about 10 calls for 375 items, within one day of the free limit.
  Every prompt and answer is saved with the model version Gemini reports (response.model_version and
  the listed version), as for the other judges. A call stopped by the daily limit resumes the next day
  with the unfinished batches; finished batches are never sent again.
- It never sees the condition, the run, the law text, the knowledge block, the reference model or any
  result.
- Input per item: the process description the generator received (data/final_cases/<case>/description.txt,
  identical for C1-C3), the legal task's name, the model's tasks in flow order with the legal task marked,
  and the tasks directly before and after it. Items are shuffled (seed 42) and carry only a random id.
- Question: "Is this step at a sensible point in the process?" Answer: right place / wrong place /
  cannot tell, plus a reason of at most 20 words.
- Rule given to the judge: a step is in the RIGHT place if (a) it comes after the tasks or events it needs
  (for example, the data is collected before it is used, the order exists before it is confirmed), (b) it
  comes before the tasks that depend on it or that it must precede (for example, information before data
  is collected or before the contract is concluded, the customer's agreement before charging), and (c) it
  is on a path that runs in the situation the step is about. WRONG place = (a), (b) or (c) is violated.
  CANNOT TELL = the description and the step do not allow a decision.
- Answer format: one JSON object per batch with one entry per id. Code checks that every id is answered
  exactly once with a valid label; a batch with missing or invalid ids is sent once more with only those
  ids; anything still missing counts as "cannot tell" and is reported.

## 5. Measures
1. Legal tasks in the right place and connected, per condition and study: count and share
   (bases and variants separately).
2. Target step present AND in the right place (variants): per condition, of 42 models (final, Gemma);
   the target task is the one the target-step judge named (target_step_task in final_evaluation.csv).
3. Tests (final study and Gemma, each on its own, never pooled): two-sided Wilcoxon signed-rank on
   per-variant counts of measure 2, C2 vs C1 and C3 vs C2, Holm over these two; rank-biserial r.
   Reported as an analysis added after the results.
- "Cannot tell" and "not connected" both count as NOT in the right place for measure 2; their numbers
  are reported separately.

## 6. Checks of the judge
- Lina: random 20 items (seed 42) with the same input, without the judge's answer first; then right/wrong.
  Rule: at least 16 of 20 agreements -> the measure is used; fewer -> reported only with that warning.
  New row in Table 3.4.
- Second opinion: Claude in a fresh claude.ai chat (no API, answer pasted back) on 40 items = Lina's 20 + 20 more (seed 42), same input
  and rule. Agreement with Gemini reported (count and Cohen's kappa).

## 7. Files
- scripts/placement_judge.py: export (step A, items, batches), judge (Gemini, resume, retry round),
  sheets (Lina's 20, Claude's 40 prompt), score (measures 1-3, agreement). Prompt: prompts/placement_judge_prompt.txt.
  Settings: config.yaml placement.
- Results only in results/placement/ (items.json, gemini/, check_lina.md, claude_check/, placement_*.csv,
  placement_checks.json); log results/logs/PLACEMENT_placement_gemini*.jsonl. Nothing else changes.
- Tests with mock answers in tests/test_placement_judge.py.

## 8. In the thesis
3.7.3 (new paragraph: placement check), 3.8 (added analysis), 3.9 Table 3.4 (Lina + Claude rows),
4.3 (result), 5.1.4 (the sentence "where in the process a legal step was inserted was not evaluated"
is replaced by the result), 5.2 (judge is Gemini; checked by Lina and Claude).

## 9. Your decisions (defaults given)
1. Judge Gemini API with Lina's own key (about 10 calls, only after a message starting "REAL RUN"),
   Lina 20 + Claude 40 as checks. (default: yes)
2. Pass rule 16 of 20. (default: yes)
3. Other areas and GRIPL-v2 Part B added later, after their Groq classifier. (default: yes)
