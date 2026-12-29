# Exploratory score: the normal process, legal steps aside (22 Nov 2026)

Status: **EXPLORATORY, added after the final results were seen** (FIX_LOG M63). It does not replace any result of
the frozen plan (docs/prereg_final_analysis_20nov.md): F1 and target_step_present stay the primary results. Reported
beside them, labelled as an analysis added after the results.

## Question

Apart from legal steps, did each condition model the normal business process as well as C1?

## Why

The PMo reference models contain no legal steps. Plain F1 therefore counts every legal task as an error, also a
correct one, and on the variants the reference holds the expected step under one fixed name that the label matcher
rarely accepts. The existing "knowledge-traceable" flag cannot separate legal from normal tasks fairly: it is never
computed for C1 and errs both ways (FIX_LOG M63).

## Data

The 3 final runs (final_rep1..3), C1 / C2 / C3, all 27 cases; the same scored model as the main evaluation (valid
file, or its rescued copy; a model that is neither scores 0).

## Steps

1. **Reference:** the BASE reference model of the case (`data/final_cases/<base>/reference.bpmn`), for bases and
   variants alike. So the variant's legal step is not in the reference.
2. **Matching:** the same task matcher as the main evaluation (all-MiniLM-L6-v2, one-to-one, threshold 0.75) between
   ALL generated tasks and the base reference tasks.
3. **Legal tasks:** a classifier (`prompts/legal_task_classifier.txt`; gpt-oss-120b on Groq, temperature 0, the
   judge's model) sees ONLY the task names of one model, numbered, and lists the numbers of the tasks that are legal
   steps, with a short reason. Never the condition, knowledge block, description or reference. Tasks it does not list
   are normal. A number outside the list is ignored and counted. One call per model.
4. **Scores** (only UNMATCHED tasks can be removed; a task that matches a base task stays, it does a normal step):
   - `base_recall` = matched / base reference tasks. Does not depend on the classifier.
   - `base_precision` = matched / (generated tasks - unmatched legal tasks).
   - `base_f1` from these two.
   - Beside them: `base_precision_all` (no task removed), `n_extra_legal`, `n_extra_normal`.
5. **Tables:** mean of case means per condition (all 27, bases, variants), and C3 vs C1, C3 vs C2, C2 vs C1 on
   `base_f1`, `base_recall`, `base_precision`: median paired difference with bootstrap 95% CI and rank-biserial, and an
   uncorrected Wilcoxon p, labelled exploratory (no Holm, no claim of significance).
6. **Check:** Lina checks 20 classifier decisions on unmatched tasks (seed 42, over all runs and conditions);
   agreement is reported. The result stands as computed.

## Order

Rules (this file) -> build + tests (no model call) -> REAL RUN `scripts.final_legal_tasks` (Groq) ->
`src.evaluate_base_process` (no model call) -> Lina's 20-item check.
