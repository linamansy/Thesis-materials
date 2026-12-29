"""Version J3 of the retrieval (docs/prereg_fvg_combined_18nov.md section 3): J2 with a per-sentence judge.

J3 makes NO search and asks NO legal questions of its own. It takes J2's saved result of the same case (sentences,
legal questions, query hits, candidates with their best scores, from src/retrieval/legal_question_judge.py), so the
only difference from J2 is the judge:

  found for   for each candidate, the sentence numbers whose legal questions found it (an issue asked for two
              sentences counts for both)
  judge       SentenceJudgeAgent (gpt-6-luna), ONE call per case: the numbered sentences + every candidate with
              "Found for sentences"; for every sentence 0-2 ids. A sentence missing from the answer gets nothing
              (logged); a repeated sentence number: the first answer counts. Ids are cleaned (bracket rule, FIX_LOG
              Milestone 17); ids not among the candidates are dropped and logged. An answer that stays invalid ->
              empty final set (logged as failed). With no candidate, the judge is not called (logged as skipped).
  final set   the union of all chosen ids, each once; more than max_chosen (10) -> the max_chosen with the best
              search score (ties by id), the rest logged as trimmed; ordered as J2 (by article, best score first;
              passages in legal order). No neighbours, no padding.

No model call happens here except through the agent.
"""

from src.retrieval.dense_judge import clean_id


def found_for(j2_result: dict) -> dict[str, list[int]]:
    """{passage id: sorted sentence numbers whose issues found it} from J2's sentences and query hits."""
    hits_of = {q["query"]: [h["passage_id"] for h in q["hits"]] for q in j2_result["queries"]}
    found: dict[str, set[int]] = {}
    for sentence in j2_result["sentences"]:
        for issue in sentence["issues"]:
            for pid in hits_of.get(issue, []):
                found.setdefault(pid, set()).add(sentence["n"])
    return {pid: sorted(ns) for pid, ns in found.items()}


def judge_case(case_id: str, j2_result: dict, agent, j2_rag, max_chosen: int) -> dict:
    """J3's result for one case. j2_rag: the LegalQuestionJudgeRag that made j2_result (its passages and grouping)."""
    sentences = [s["sentence"] for s in j2_result["sentences"]]
    best = {c["passage_id"]: c["score"] for c in j2_result["candidates"]}
    found = found_for(j2_result)
    judge = {"per_sentence": [], "missing_sentences": [], "chosen": [], "dropped_ids": [], "trimmed": [],
             "failed": False, "skipped": not best}
    if best:
        candidates = [(j2_rag.by_id[pid], found.get(pid, [])) for pid in best]   # J2 keeps them best first
        output = agent.run(case_id, sentences=sentences, candidates=candidates)
        judge["failed"] = output is None
        answers = {}
        for answer in (output.sentences if output else []):
            answers.setdefault(answer.n, answer.chosen)   # first answer for a number
        if output is not None:
            judge["missing_sentences"] = [n for n in range(1, len(sentences) + 1) if n not in answers]
        seen = set()
        for n in sorted(answers):
            entry = {"n": n, "chosen": []}
            for choice in answers[n]:
                pid = clean_id(choice.passage_id)
                record = {"passage_id": pid, "reason": choice.reason}
                if pid != choice.passage_id:
                    record["raw_id"] = choice.passage_id
                if pid in best:
                    entry["chosen"].append(record)
                    if pid not in seen:
                        seen.add(pid)
                        judge["chosen"].append(pid)
                else:
                    judge["dropped_ids"].append(record | {"n": n})
            judge["per_sentence"].append(entry)
    ranked = sorted(((pid, best[pid]) for pid in judge["chosen"]), key=lambda item: (-item[1], item[0]))
    kept, judge["trimmed"] = ranked[:max_chosen], [pid for pid, _ in ranked[max_chosen:]]
    scores = dict(kept)
    passages = [{"rank": r, "passage_id": pid, "text": j2_rag.by_id[pid].text, "via": "judge", "score": scores[pid]}
                for r, pid in enumerate(j2_rag.dense.group(kept, []), start=1)] if kept else []
    return {"j2_from": "J2 result of the same run (sentences, questions, queries, candidates)",
            "sentences": j2_result["sentences"], "candidates": j2_result["candidates"],
            "found_for": found, "judge": judge, "passages": passages}
