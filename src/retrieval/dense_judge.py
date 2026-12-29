"""DenseJudgeRag: version J of the retrieval test (docs/prereg_dense_judge_16nov.md section 3).

  candidates  per step, the `candidates_per_step` (20, J deviation 1) passages with the highest cosine similarity among all passages
              (plain passage text, the vectors of arm P), query = the step's quote; no threshold
  judge       DenseJudgeAgent (gpt-6-luna) gets the step and its candidates and names 0-3 that apply; code keeps
              only ids among the step's candidates (others are dropped and logged); a step whose answer stays
              invalid contributes nothing (logged as failed)
  merge       the chosen passages of all steps, each once, with its best cosine score; best first; at most
              `max_passages` (20); no neighbours, no padding (a case may end with 0 passages)
  order       grouped by article (articles by best score, passages in legal order), as DenseRag

A repeated quote is judged once (the first step with it). No model call happens here except through the agent.
"""

from src.retrieval.dense_rag import DenseRag, DenseRagSettings


def clean_id(raw: str) -> str:
    """Bracket fix (FIX_LOG Milestone 17): the judge sometimes writes an id with its square brackets
    ("[ECD-Art11-2]"); strip surrounding whitespace and one pair of brackets. Nothing else is changed."""
    pid = raw.strip()
    if pid.startswith("[") and pid.endswith("]"):
        pid = pid[1:-1].strip()
    return pid


class DenseJudgeRag:
    def __init__(self, passages, embedder, judge, candidates_per_step: int = 10, max_passages: int = 20):
        self.dense = DenseRag(passages, embedder, DenseRagSettings(top_k_per_query=candidates_per_step,
                                                                   max_hits=max_passages, max_passages=max_passages,
                                                                   neighbours=0))
        self.passages = passages
        self.by_id = {p.id: p for p in passages}
        self.judge = judge
        self.candidates_per_step = candidates_per_step
        self.max_passages = max_passages

    def retrieve_steps(self, case_id: str, steps: list[dict]) -> dict:
        """All stages of one case; "passages" is the final set (rank, passage_id, text, via, score)."""
        unique = []
        seen = set()
        for step in steps:
            quote = step["quote"].strip()
            if quote and quote not in seen:
                seen.add(quote)
                unique.append(step)
        if not unique:
            raise ValueError(f"{case_id}: no step with a quote")
        vectors = self.dense.embedder.embed([s["quote"].strip() for s in unique])
        queries, best = [], {}
        for step, vector in zip(unique, vectors):
            candidates = self.dense.query_hits(vector)   # top candidates_per_step, no threshold
            scores = dict(candidates)
            output = self.judge.run(case_id, step=step, candidates=[self.by_id[pid] for pid, _ in candidates])
            chosen, dropped = [], []
            for choice in (output.chosen if output else []):
                pid = clean_id(choice.passage_id)
                record = {"passage_id": pid, "reason": choice.reason}
                if pid != choice.passage_id:
                    record["raw_id"] = choice.passage_id
                (chosen if pid in scores else dropped).append(record)
            for c in chosen:
                pid = c["passage_id"]
                best[pid] = max(best.get(pid, float("-inf")), scores[pid])
            queries.append({"query": step["quote"].strip(), "step_id": step.get("step_id"),
                            "hits": [{"passage_id": pid, "score": s} for pid, s in candidates],
                            "chosen": chosen, "dropped_ids": dropped, "failed": output is None})
        merged = sorted(best.items(), key=lambda item: (-item[1], item[0]))
        kept = merged[:self.max_passages]
        passages = [{"rank": r, "passage_id": pid, "text": self.by_id[pid].text, "via": "judge",
                     "score": dict(kept)[pid]}
                    for r, pid in enumerate(self.dense.group(kept, []), start=1)] if kept else []
        return {"queries": queries, "merged": [{"passage_id": pid, "score": s} for pid, s in merged],
                "passages": passages}
