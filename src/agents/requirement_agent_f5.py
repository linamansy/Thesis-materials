"""RequirementAgentF5: C3 v2's requirement step plus build fix F5, the requirement retry (default OFF).

Switched on only by config.yaml study2_run.requirement_retry or `src/run_study2.py --requirement-retry` (development
runs only: refused for the Study 2 and Part B pass ids). With the switch off nothing here is used, and C3 v2 runs
exactly as frozen (tests/c3_v2_hashes.json).

F5 (13 Nov 2026): when RequirementAgentV2.write() ends with requirement_invalid (both v2 attempts failed the code checks;
not when no answer was valid JSON), ONE more call is made:
  1. Code lists phrases copied verbatim from the passage:
       duty phrases     the THEN part, and its pieces between commas, semicolons and colons (at least MIN_DUTY_WORDS
                        words each; the same minimum as the duty check)
       trigger phrases  every clause of the FULL passage from a condition marker up to the next comma, full stop or
                        semicolon (RequirementCheckerV2's CLAUSE_PATTERN, imported, never copied), at least
                        MIN_TRIGGER_WORDS words
  2. The unchanged v2 requirement prompt is sent with the note prompts/requirement_retry_note_f5.txt (the lists filled
     in) in place of v2's check note. The model must pick its triggers and duty.from_then from the lists.
  3. The answer gets every v2 check unchanged (RequirementAgentV2.check_attempt), plus one EXTRA check: each trigger
     and duty.from_then must equal a listed phrase (case and spacing ignored). No check is loosened.
  Passed: the answer becomes the requirement; the attempt is appended to "attempts" (so the event check reads it as
  the last attempt) and also kept under "requirement_retry". Failed, skipped or no valid JSON: the v2 result is
  returned unchanged, with only the key "requirement_retry" added (audit trail).
  Skipped without a call: no duty phrase, or the rule has a situational IF item and there is no trigger phrase
  (the answer could not pass the checks).

Labels never change here: F5 runs only inside box 4, which OrchestratorV2 calls only for APPLICABLE_LABELS (Applicable
and Applicable (conditional), main rules and sub-rules). The note is generic: no case, law or article words.
"""

import re

from src.agents.requirement_agent_v2 import RequirementAgentV2
from src.config import project_path
from src.mediation.requirement_checker_v2 import CLAUSE_PATTERN, MIN_DUTY_WORDS, words

NOTE_FILE = "prompts/requirement_retry_note_f5.txt"
MIN_TRIGGER_WORDS = 2      # a condition marker and at least one more word
PIECE_SPLIT = re.compile(r"[,;:]")


def unique(phrases: list[str]) -> list[str]:
    seen, out = set(), []
    for p in phrases:
        key = normalised(p)
        if key and key not in seen:
            seen.add(key)
            out.append(p)
    return out


def normalised(text: str) -> str:
    return " ".join((text or "").split()).casefold()


def duty_phrases(then: str) -> list[str]:
    """The THEN part and its pieces between , ; : (each a verbatim substring of THEN), at least MIN_DUTY_WORDS words."""
    whole = then.strip().rstrip(".").strip()
    pieces = [p.strip() for p in PIECE_SPLIT.split(whole)]
    return unique([p for p in [whole] + pieces if len(words(p)) >= MIN_DUTY_WORDS])


def trigger_phrases(passage_text: str) -> list[str]:
    """Every condition clause of the full passage (verbatim), at least MIN_TRIGGER_WORDS words."""
    clauses = [m.group(0).strip() for m in CLAUSE_PATTERN.finditer(passage_text)]
    return unique([c for c in clauses if len(words(c)) >= MIN_TRIGGER_WORDS])


def phrase_lines(phrases: list[str]) -> str:
    return "\n".join(f'- "{p}"' for p in phrases) or "none"


class RequirementAgentF5(RequirementAgentV2):
    """RequirementAgentV2 with one retry, after a failed code check, that picks triggers and duty from code lists."""

    def __init__(self, llm, logger, max_retries: int | None = None, config: dict | None = None):
        super().__init__(llm, logger, max_retries, config)
        self.note_template = "\n\n" + project_path(NOTE_FILE).read_text(encoding="utf-8").strip()

    def f5_note(self, trigger_list: list[str], duty_list: list[str]) -> str:
        return self.note_template.format(trigger_phrases=phrase_lines(trigger_list),
                                         duty_phrases=phrase_lines(duty_list))

    def write(self, case_id: str, if_items: list[dict] | None = None, case_events: list[dict] | None = None,
              **inputs) -> dict | None:
        """RequirementAgentV2.write(); on requirement_invalid, the F5 retry (see the module text)."""
        result = super().write(case_id, if_items=if_items, case_events=case_events, **inputs)
        if result is None or not result["requirement_invalid"]:
            return result
        retry = self.requirement_retry(case_id, if_items, case_events or [], inputs)
        result["requirement_retry"] = retry
        if retry["passed"]:
            result["attempts"].append(retry["attempt"])
            result.update(requirement=retry["attempt"]["requirement"], requirement_invalid=False)
        return result

    def requirement_retry(self, case_id: str, if_items: list[dict] | None, case_events: list[dict],
                          inputs: dict) -> dict:
        trigger_list = trigger_phrases(inputs["passage_text"])
        duty_list = duty_phrases(inputs["then"])
        record = {"trigger_phrases": trigger_list, "duty_phrases": duty_list, "skipped": None, "passed": False,
                  "attempt": None}
        situational = any(item.get("kind") == "situation" for item in (if_items or []))
        if not duty_list:
            record["skipped"] = "no duty phrase in the THEN part"
            return record
        if situational and not trigger_list:
            record["skipped"] = "the rule has situational conditions but the passage has no condition clause"
            return record
        self.check_note = self.f5_note(trigger_list, duty_list)
        try:
            output = self.run(case_id, case_events=case_events, **inputs)
        finally:
            self.check_note = ""
        if output is None:
            record["skipped"] = "no valid JSON after the JSON retry"
            return record
        attempt = self.check_attempt(output, if_items, case_events, inputs)
        attempt["problems"] = self.list_problems(output, trigger_list, duty_list) + attempt["problems"]
        attempt["requirement_retry"] = True
        record.update(attempt=attempt, passed=not attempt["problems"])
        return record

    def check_attempt(self, output, if_items: list[dict] | None, case_events: list[dict], inputs: dict) -> dict:
        """The attempt record and problems exactly as RequirementAgentV2.write() makes them (same checks, same keys)."""
        problems = (self.checker.problems(output.requirement, inputs["passage_text"])
                    + self.checker.quote_problems(output, inputs["description"], inputs["passage_text"],
                                                  inputs["then"], if_items)
                    + self.checker.case_event_problems(output, case_events))
        duty = getattr(output, "duty", None)
        return {"requirement": output.requirement, "step_quote": output.step_quote,
                "triggers": [t.model_dump() for t in output.triggers],
                "duty": duty.model_dump() if duty else None,
                "case_events": [c.model_dump() for c in getattr(output, "case_events", [])],
                "case_events_given": case_events, "problems": problems,
                "canonical_quotes": self.checker.canonical_quotes(output, inputs["description"],
                                                                  inputs["passage_text"], inputs["then"]),
                "measures": self.checker.measure(output.requirement, inputs["passage_text"])}

    @staticmethod
    def list_problems(output, trigger_list: list[str], duty_list: list[str]) -> list[str]:
        """The extra F5 check: every trigger and duty.from_then is one of the listed phrases."""
        triggers = {normalised(p) for p in trigger_list}
        duties = {normalised(p) for p in duty_list}
        found = [f'the trigger "{t.trigger}" is not one of the TRIGGER PHRASES' for t in output.triggers
                 if normalised(t.trigger) not in triggers]
        duty = getattr(output, "duty", None)
        if duty is None or normalised(duty.from_then) not in duties:
            found.append(f'the duty from_then "{duty.from_then if duty else ""}" is not one of the DUTY PHRASES')
        return found
