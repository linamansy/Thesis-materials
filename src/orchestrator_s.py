"""OrchestratorS: mediation as two agents (docs/prereg_mediation_s_20nov.md).

  1 ApplicabilityAgentS  applicability: applies / may apply / does not apply for every retrieved paragraph (one call).
                         Then checks 1, 2, 3 and 5 of C3sMediator, unchanged (src/mediation/c3s_checks.py).
  2 RequirementAgentS  transformation: what the business must do, only for the paragraphs that now apply or may
                         apply (one call, none if there are none). Then check 4 on each sentence: at most 2 sentences
                         and `max_words` words, no banned phrase (whole words), and not starting with "if" (the block
                         adds its own "If <open condition>,"). Any failure -> that call is made once more; a sentence
                         that still fails is left out (label kept), as in C3s.

Retrieval is not part of this: it ran before and gave the paragraphs. The output has the same shape as
C3sMediator.mediate, so src/mediation/c3s_block.py builds the knowledge block unchanged. "calls" counts both agents'
calls (repeats included); "requirement_calls" only the second agent's.
"""

import re

from src.mediation.c3s_checks import APPLIES, MAY_APPLY, NOT_STATED, C3sMediator, requirement_problems
from src.retrieval.dense_judge import clean_id
from src.retrieval.legal_question_judge import split_sentences

STARTS_WITH_IF = re.compile(r"^\s*if\b", flags=re.IGNORECASE)


class OrchestratorS(C3sMediator):
    def __init__(self, decision_agent, requirement_agent, stopwords, key_fact_min_share: float, max_sentences: int,
                 max_words: int, banned_phrases: list[str]):
        super().__init__(decision_agent, stopwords, key_fact_min_share, max_sentences, max_words, banned_phrases)
        self.requirement_agent = requirement_agent

    def sentence_problems(self, text: str) -> list[str]:
        problems = requirement_problems(text, self.max_sentences, self.max_words, self.banned)
        if STARTS_WITH_IF.match(text):
            problems.append("starts with if")
        return problems

    def write(self, case_id: str, sentences: list[str], items: list[dict]) -> dict | None:
        """One call of the requirement agent -> {id: text} for the asked ids (first entry per id); None if invalid."""
        output = self.requirement_agent.run(case_id, sentences=sentences, items=items)
        if output is None:
            return None
        asked, texts = {it["passage"].id for it in items}, {}
        for entry in output.requirements:
            pid = clean_id(entry.passage_id)
            if pid in asked and pid not in texts:
                texts[pid] = entry.requirement.strip()
        return texts

    def requirements(self, case_id: str, sentences: list[str], results: list[dict], passages) -> int:
        """Fill result["requirement"] for every paragraph that applies / may apply (checks logged in result["checks"]).
        Returns the number of requirement calls."""
        by_id = {p.id: p for p in passages}
        items = [{"passage": by_id[r["passage_id"]], "label": r["label"], "sentence": r["sentence"],
                  "missing": "" if r["missing"] == NOT_STATED else r["missing"]}
                 for r in results if r["label"] in (APPLIES, MAY_APPLY) and r["model_label"] is not None]
        if not items:
            return 0
        calls, texts = 1, self.write(case_id, sentences, items)
        if texts is not None and any(self.sentence_problems(t) for t in texts.values()):
            calls += 1                                                   # check 4: one more call
            second = self.write(case_id, sentences, items)
            if second is not None:
                texts = second
        for r in results:
            if r["passage_id"] not in {it["passage"].id for it in items}:
                continue
            text = (texts or {}).get(r["passage_id"])
            if not text:
                r["checks"].append("4: no requirement written")
                continue
            problems = self.sentence_problems(text)
            if problems:
                r["checks"].append("4: requirement left out (" + "; ".join(problems) + ")")
            else:
                r["requirement"] = text
        return calls

    def mediate(self, case_id: str, description: str, passages) -> dict:
        sentences = split_sentences(description)
        kept, dropped = self.call(case_id, sentences, passages)          # agent 1; checks 5 (ids) inside call()
        results = []
        for p in passages:
            j = (kept or {}).get(p.id)
            if j is None:                                                # check 3
                results.append({"passage_id": p.id, "model_label": None, "label": MAY_APPLY, "sentence": None,
                                "key_fact": "", "missing": NOT_STATED, "requirement": "", "reason": "",
                                "checks": ["3: not judged"]})
            else:
                results.append(self.judge_one(p, j, sentences))          # checks 1 and 2
        requirement_calls = self.requirements(case_id, sentences, results, passages)   # agent 2 and check 4
        return {"sentences": sentences, "results": results, "dropped_ids": dropped, "calls": 1 + requirement_calls,
                "requirement_calls": requirement_calls, "answer_failed": kept is None}
