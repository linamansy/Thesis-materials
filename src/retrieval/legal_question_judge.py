"""LegalQuestionJudgeRag: version J2 of the retrieval test (docs/prereg_dense_j2_17nov.md section 3).

  sentences   the description split WITHOUT a model (split_sentences): every non-empty line, then after ".", "!" or
              "?" followed by a space and a capital letter, a quote mark or "("; every sentence is used (no step list)
  questions   LegalQuestionAgent (gpt-6-luna), ONE call per case: up to 2 legal issues per sentence, or none; a
              sentence missing from the answer gets no issue (logged); an answer that stays invalid -> empty final
              set (logged as questions_failed)
  search      every issue (repeated ones once) is a query; per query the `top_k` (3) passages with the highest cosine
              similarity among all passages (plain passage text = arm P's vectors); no threshold; candidates = the
              union, each passage once with its best score, best first
  judge       CaseJudgeAgent (gpt-6-luna), ONE call per case: the whole description + all candidates; 0-10 ids; ids
              are cleaned (bracket rule, FIX_LOG Milestone 17); only ids among the candidates are kept, others are
              dropped and logged; an answer that stays invalid -> empty final set (logged as judge failed). With no
              candidate at all, the judge is not called (logged as skipped).
  final set   the chosen passages, grouped by article (articles by best score, passages in legal order), as J;
              no neighbours, no padding (a case may end with 0 passages)

No model call happens here except through the two agents.
"""

import re

from src.retrieval.dense_judge import clean_id
from src.retrieval.dense_rag import DenseRag, DenseRagSettings

SENTENCE_END = re.compile(r"(?<=[.!?])\s+(?=[A-Z\"(])")


def split_sentences(description: str) -> list[str]:
    sentences = []
    for line in description.splitlines():
        line = line.strip()
        if line:
            sentences += [s.strip() for s in SENTENCE_END.split(line) if s.strip()]
    return sentences


class LegalQuestionJudgeRag:
    def __init__(self, passages, embedder, question_agent, judge_agent, top_k: int = 3):
        self.dense = DenseRag(passages, embedder, DenseRagSettings(top_k_per_query=top_k, max_hits=top_k,
                                                                   max_passages=top_k, neighbours=0))
        self.by_id = {p.id: p for p in passages}
        self.question_agent = question_agent
        self.judge_agent = judge_agent
        self.top_k = top_k

    def questions(self, case_id: str, sentences: list[str]) -> dict:
        """Issues per sentence: {"per_sentence": [...], "missing": [n, ...], "failed": bool}."""
        output = self.question_agent.run(case_id, sentences=sentences)
        if output is None:
            return {"per_sentence": [], "missing": [], "failed": True}
        by_n = {}
        for line in output.lines:
            by_n.setdefault(line.n, [i.strip() for i in line.issues if i.strip()])   # first answer for a number
        per_sentence = [{"n": n, "sentence": s, "issues": by_n.get(n, [])} for n, s in enumerate(sentences, start=1)]
        return {"per_sentence": per_sentence, "missing": [n for n in range(1, len(sentences) + 1) if n not in by_n],
                "failed": False}

    def retrieve_case(self, case_id: str, description: str) -> dict:
        """All stages of one case; "passages" is the final set (rank, passage_id, text, via, score)."""
        sentences = split_sentences(description)
        if not sentences:
            raise ValueError(f"{case_id}: no sentence in the description")
        q = self.questions(case_id, sentences)
        issues = list(dict.fromkeys(i for s in q["per_sentence"] for i in s["issues"]))
        queries, best = [], {}
        if issues:
            for issue, vector in zip(issues, self.dense.embedder.embed(issues)):
                hits = self.dense.query_hits(vector)   # top_k, no threshold
                queries.append({"query": issue, "hits": [{"passage_id": pid, "score": s} for pid, s in hits]})
                for pid, s in hits:
                    best[pid] = max(best.get(pid, float("-inf")), s)
        judge, passages, candidates = self.judge_stage(case_id, description, best)
        return {"sentences": q["per_sentence"], "missing_sentences": q["missing"], "questions_failed": q["failed"],
                "queries": queries, "candidates": [{"passage_id": pid, "score": s} for pid, s in candidates],
                "judge": judge, "passages": passages}

    def judge_stage(self, case_id: str, description: str, best: dict) -> tuple[dict, list, list]:
        """The case judge on the candidates {passage id: best score}; returns (judge record, final set, candidates)."""
        candidates = sorted(best.items(), key=lambda item: (-item[1], item[0]))
        judge = {"chosen": [], "dropped_ids": [], "failed": False, "skipped": not candidates}
        if candidates:
            output = self.judge_agent.run(case_id, description=description,
                                          candidates=[self.by_id[pid] for pid, _ in candidates])
            judge["failed"] = output is None
            seen = set()
            for choice in (output.chosen if output else []):
                pid = clean_id(choice.passage_id)
                record = {"passage_id": pid, "reason": choice.reason}
                if pid != choice.passage_id:
                    record["raw_id"] = choice.passage_id
                if pid in best and pid not in seen:
                    seen.add(pid)
                    judge["chosen"].append(record)
                elif pid not in best:
                    judge["dropped_ids"].append(record)
        kept = sorted(((c["passage_id"], best[c["passage_id"]]) for c in judge["chosen"]),
                      key=lambda item: (-item[1], item[0]))
        passages = [{"rank": r, "passage_id": pid, "text": self.by_id[pid].text, "via": "judge", "score": dict(kept)[pid]}
                    for r, pid in enumerate(self.dense.group(kept, []), start=1)] if kept else []
        return judge, passages, candidates

    def rejudge(self, case_id: str, description: str, saved: dict) -> dict:
        """The judge stage ONLY, on the questions and candidates of an earlier result of the same case (no question
        call, no search): used to compare two judges on identical candidates (docs/prereg_fvi_final_18nov.md)."""
        best = {c["passage_id"]: c["score"] for c in saved["candidates"]}
        judge, passages, candidates = self.judge_stage(case_id, description, best)
        return {k: saved[k] for k in ("sentences", "missing_sentences", "questions_failed", "queries")} | {
            "candidates": [{"passage_id": pid, "score": s} for pid, s in candidates], "judge": judge,
            "passages": passages, "reused_from": "the earlier result's questions and candidates"}
