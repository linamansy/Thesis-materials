"""ApplicabilityAgentFlags: ApplicabilityAgentV2 with development-only flags, each default OFF (= v2 unchanged).

C3 v2 is hash-frozen for Study 2 (tests/c3_v2_hashes.json) and every v2 code file is also part of the C3 v3
fingerprint (src/c3_version_v3.INHERITED_V2_FILES, tests/c3_v3_hashes.json), so new behaviour lives in THIS new file,
exactly as build fix F5 (src/agents/requirement_agent_f5.py) does for the requirement step. No v2 file, prompt or
schema is changed; the flags are refused for the pass ids study2_rep<n> / study2b_rep<n> (src/run_study2.py).

Flag verifier_promotion (step h2, 14 Nov 2026; config.yaml study2_run.verifier_promotion, default false):
  After the quote check and the verifier of a look (first or second), an IF item (kind scope or situation only, never
  a role fact and never an exception) that is still not_stated, and whose closest_sentence (the sentence the check
  call copied first, ItemCheck) is VERBATIM in the description (the strict v1 QuoteChecker rule), goes ONCE to the
  SAME verifier (one VerifierCallV2: the statement as sent + that sentence, asked only whether it is TRUE).
  "yes" -> confirmed: decided_by "verifier promotion", the sentence's exact span becomes the checked quote
  (quotes_canonical), so ResolverV2 counts it. "no" -> the item stays not_stated. A promotion can never make an item
  contradicted (the verifier is never asked whether the statement is false here). Role facts are excluded because the
  role rule R3 decides roles; exceptions are excluded because a promoted exception would BLOCK a rule.

Flag quote_ellipsis_tolerant (fix 2, 15 Nov 2026; config.yaml study2_run.quote_ellipsis_tolerant, default false):
  A DESCRIPTION quote with an ellipsis ("..." or "…") counts as found by the same rule as the law quote since fix B
  (src/mediation/relevance_v2_checker.py, RelevanceV2Checker.law_quote_match, reused as is, not copied): the quote is
  split at the ellipses and accepted only if every fragment has at least MIN_FRAGMENT_WORDS (4) words, is found by
  the tolerant match_quote rule of every v2 quote, and comes after the previous fragment in the description. The
  canonical quote is the fragments' exact spans joined with " ... ". A quote without an ellipsis is checked exactly
  as before (match_quote); with the flag off every quote is.

verify() below is a copy of the frozen ApplicabilityAgentV2.verify (it may not be edited in place) with the
promotion step added at the end; with every flag off it does exactly what v2 does, which
tests/test_verifier_promotion.py proves on the same mock answers.
"""

from src.agents.applicability_agent_v2 import ApplicabilityAgentV2, CheckOutputV2
from src.mediation.quote_checker import QuoteChecker, match_quote
from src.mediation.relevance_v2_checker import RelevanceV2Checker

# Only the IF items built from the split and the scope rule may be promoted (see the module text).
PROMOTION_KINDS = ("scope", "situation")
PROMOTED_BY = "verifier promotion"


class ApplicabilityAgentFlags(ApplicabilityAgentV2):
    """ApplicabilityAgentV2 plus the development flags; every flag off = v2, answer for answer."""

    def __init__(self, llm, logger, max_retries: int | None = None, config: dict | None = None,
                 verifier_promotion: bool = False, quote_ellipsis_tolerant: bool = False, **options):
        """verifier_promotion: step h2; quote_ellipsis_tolerant: fix 2 (see the module text). options: the v2
        ablation switches (case_events, sub_rules, event_check), passed on unchanged."""
        super().__init__(llm, logger, max_retries, config, **options)
        self.verifier_promotion = verifier_promotion
        self.quote_ellipsis_tolerant = quote_ellipsis_tolerant
        self.strict_quote_checker = QuoteChecker()   # "verbatim" = the strict v1 check, not the tolerant match_quote

    def match_description_quote(self, quote: str | None, description: str):
        """The quote check of one description quote: the frozen v2 rule (match_quote), or with quote_ellipsis_tolerant
        on the fragment rule of the law quote (fix B), which is match_quote itself for a quote without an ellipsis."""
        if self.quote_ellipsis_tolerant:
            return RelevanceV2Checker.law_quote_match(quote, description)
        return match_quote(quote, description)

    def verify(self, case_id: str, items: list[dict], answer: CheckOutputV2, description: str, look: str) -> bool:
        """A copy of the frozen ApplicabilityAgentV2.verify (see the module text) with two changes: the quote check
        goes through match_description_quote (identical while no flag is on), and the promotion step (h2) runs after
        the verifier (a no-op while verifier_promotion is off)."""
        by_id = {r.id: r for r in answer.results}
        for item in items:
            result = by_id[item["id"]]
            matches = [self.match_description_quote(q, description) for q in result.quotes]
            canonical = list(dict.fromkeys(c for found, c in matches if found))
            found = bool(canonical) if any(f is not None for f, _ in matches) else None
            downgraded = result.status != "not_stated" and not found
            status = "not_stated" if downgraded else result.status
            item.update(status=status, original_status=result.status, quotes=result.quotes,
                        quotes_found=[f for f, _ in matches], quotes_canonical=canonical, quote_found=found,
                        downgraded=downgraded, decided_by=look if status != "not_stated" else None,
                        downgrade_cause="quote not found" if downgraded else None, verifier=None)
        if not self.run_verifier(case_id, items):
            return False
        return self.promote_not_stated(case_id, items, by_id, description, look)

    def promote_not_stated(self, case_id: str, items: list[dict], by_id: dict, description: str, look: str) -> bool:
        """Step h2 (flag verifier_promotion, default off: nothing runs and nothing is recorded). See the module text.
        Returns False if a verifier call has no valid answer after its retry."""
        if not self.verifier_promotion:
            return True
        for item in items:
            if item["status"] != "not_stated" or item.get("kind") not in PROMOTION_KINDS:
                continue
            sentence = by_id[item["id"]].closest_sentence
            if not self.strict_quote_checker.found(sentence, description):
                continue
            found, canonical = match_quote(sentence, description)   # the exact span of the verbatim sentence
            if not found:
                continue
            verdict = self.verifier_call.run(case_id, statement=item.get("text_sent", item["text"]),
                                             quotes=[canonical], truth="true")
            if verdict is None:
                return False
            item["verifier_promotion"] = {"closest_sentence": sentence, "canonical": canonical, "look": look,
                                          "answer": verdict.answer, "reason": verdict.reason}
            if verdict.answer == "yes":
                item.update(status="confirmed", decided_by=PROMOTED_BY, quote_found=True,
                            quotes_canonical=[canonical], downgraded=False, downgrade_cause=None)
        return True
