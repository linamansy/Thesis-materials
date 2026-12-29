"""C3sMediator: the simple mediation C3s (docs/prereg_mediation_simple_18nov.md sections 2-3).

One call of C3sMediationAgent per process, then five checks by code. A failed check never drops a law; it moves
"applies" down to "may apply" (and is recorded in "checks"):

  1 key fact     "applies" needs a sentence number that exists and a key fact of which at least `key_fact_min_share`
                 (60%) of the content words (stemmed, stop words removed: the keyword search's tokenize) are in that
                 sentence; otherwise -> "may apply"
  2 missing      "applies" with an open condition -> "may apply"; "may apply" without one -> shown as "the facts deciding
                 this are confirmed" (recorded as not stated by the model)
  3 no drops     every retrieved paragraph gets a result; a paragraph the model skipped -> "may apply (not judged)"
  4 describes    every requirement of "applies" / "may apply": at most 2 sentences and `max_words` words, none of the
                 banned phrases (whole words, case ignored); any failure -> the whole call is made once more and the
                 checks start again from the new answer; still failing -> that requirement is left out (label kept)
  5 retrieved    only ids among the retrieved paragraphs are kept (bracket cleaning as J2); others are logged as dropped

An answer that stays invalid (after BaseAgent's retry) -> every paragraph "may apply (not judged)".
No model call happens here except through the agent.
"""

import re

from src.retrieval.dense_judge import clean_id
from src.retrieval.legal_question_judge import split_sentences
from src.retrieval.text_processing import tokenize

APPLIES, MAY_APPLY, NOT_APPLY = "applies", "may apply", "does not apply"
NOT_STATED = "the facts deciding this are confirmed"
SENTENCE_END = re.compile(r"(?<=[.!?])\s+")


def key_fact_share(key_fact: str, sentence: str, stopwords) -> float:
    """Share of the key fact's content words that also appear in the sentence (0.0 if it has none)."""
    fact = tokenize(key_fact, stopwords)
    if not fact:
        return 0.0
    words = set(tokenize(sentence, stopwords))
    return sum(1 for w in fact if w in words) / len(fact)


def requirement_problems(text: str, max_sentences: int, max_words: int, banned: list[str]) -> list[str]:
    """What is wrong with a requirement sentence (empty list = fine)."""
    problems = []
    if len([s for s in SENTENCE_END.split(text.strip()) if s]) > max_sentences:
        problems.append("too many sentences")
    if len(text.split()) > max_words:
        problems.append("too many words")
    for phrase in banned:
        if re.search(rf"\b{re.escape(phrase)}\b", text, flags=re.IGNORECASE):
            problems.append(f"instructs: {phrase}")
    return problems


class C3sMediator:
    def __init__(self, agent, stopwords, key_fact_min_share: float, max_sentences: int, max_words: int,
                 banned_phrases: list[str]):
        self.agent = agent
        self.stopwords = stopwords
        self.min_share = key_fact_min_share
        self.max_sentences = max_sentences
        self.max_words = max_words
        self.banned = banned_phrases

    def call(self, case_id: str, sentences: list[str], passages) -> tuple[dict | None, list[dict]]:
        """One model call -> ({id: judgement}, dropped ids). None if the answer stayed invalid (check 5 applied)."""
        output = self.agent.run(case_id, sentences=sentences, passages=passages)
        if output is None:
            return None, []
        retrieved = {p.id for p in passages}
        kept, dropped = {}, []
        for j in output.paragraphs:
            pid = clean_id(j.passage_id)
            if pid in retrieved and pid not in kept:
                kept[pid] = j
            elif pid not in retrieved:
                dropped.append({"passage_id": j.passage_id, "label": j.label})
        return kept, dropped

    def requirement_failures(self, kept: dict) -> dict:
        return {pid: p for pid, j in kept.items() if j.label in (APPLIES, MAY_APPLY)
                for p in [requirement_problems(j.requirement, self.max_sentences, self.max_words, self.banned)] if p}

    def judge_one(self, p, j, sentences: list[str]) -> dict:
        """The result of one judged paragraph after checks 1 and 2 (the label may move down, never up). A decision
        without a requirement field (the split version, src/orchestrator_s.py) gets an empty requirement."""
        r = {"passage_id": p.id, "model_label": j.label, "label": j.label, "sentence": j.sentence,
             "key_fact": j.key_fact.strip(), "missing": j.missing.strip(),
             "requirement": getattr(j, "requirement", "").strip(), "reason": j.reason.strip(), "checks": []}
        if r["label"] == APPLIES:                                        # check 1
            ok = j.sentence is not None and 1 <= j.sentence <= len(sentences)
            share = key_fact_share(r["key_fact"], sentences[j.sentence - 1], self.stopwords) if ok else 0.0
            r["key_fact_share"] = round(share, 3)
            if share < self.min_share:
                r["label"] = MAY_APPLY
                r["checks"].append("1: key fact not in the sentence" if ok else "1: no valid sentence number")
        if r["label"] == APPLIES and r["missing"]:                       # check 2
            r["label"] = MAY_APPLY
            r["checks"].append("2: applies with an open condition")
        if r["label"] == MAY_APPLY and not r["missing"]:
            r["missing"] = NOT_STATED
            r["checks"].append("2: open condition not stated by the model")
        return r

    def mediate(self, case_id: str, description: str, passages) -> dict:
        """All results of one process: per paragraph (in retrieval order) the model's and the final label."""
        sentences = split_sentences(description)
        kept, dropped = self.call(case_id, sentences, passages)
        calls, failed = 1, kept is None
        if kept is not None and self.requirement_failures(kept):        # check 4: one more call
            calls += 1
            second, dropped2 = self.call(case_id, sentences, passages)
            if second is not None:
                kept, dropped = second, dropped2
        req_fail = self.requirement_failures(kept) if kept is not None else {}
        results = []
        for p in passages:
            j = (kept or {}).get(p.id)
            if j is None:                                                # check 3
                results.append({"passage_id": p.id, "model_label": None, "label": MAY_APPLY, "sentence": None,
                                "key_fact": "", "missing": NOT_STATED, "requirement": "", "reason": "",
                                "checks": ["3: not judged"]})
                continue
            r = self.judge_one(p, j, sentences)
            if p.id in req_fail and r["label"] != NOT_APPLY:             # check 4, after the second call
                r["checks"].append("4: requirement left out (" + "; ".join(req_fail[p.id]) + ")")
                r["requirement"] = ""
            if r["label"] == NOT_APPLY:
                r["requirement"] = ""
            results.append(r)
        return {"sentences": sentences, "results": results, "dropped_ids": dropped, "calls": calls,
                "answer_failed": failed}
