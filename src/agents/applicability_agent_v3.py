"""ApplicabilityAgentV3: C3 v3 for Study 2 Part B (docs/C3_V3_RULES.md, accepted 8 Nov 2026).

C3 v3 = C3 v2 plus ONE change (rule 1): when the v2 split is rejected because an IF item contains an obligation word
(config.yaml c3_v2.obligation_words: must / shall / is required to), the split is asked again ONCE, with the fixed note
of config.yaml c3_v3.obligation_retry_note added after the unchanged v2 split prompt. Everything after that second
split runs exactly as in v2 (same checks, prompts, schemas). If the second split is still rejected, the label is
"Split invalid" as in v2, with the cause of the second split.

Nothing else differs from v2 (rule 2): a valid first split gives exactly the v2 record and the v2 calls. The first,
rejected split of a retried passage is kept in the record under "obligation_retry" (audit trail).
"""

from src.agents.applicability_agent_v2 import SPLIT_INVALID, ApplicabilityAgentV2, SplitCallV2
from src.config import load_config


class SplitCallV3(SplitCallV2):
    """The v2 split call. While `note` is set, it is added after the v2 prompt (the obligation retry)."""

    def __init__(self, llm, logger, max_retries: int | None = None):
        super().__init__(llm, logger, max_retries)
        self.note = None

    def build_prompt(self, passage_id: str, passage_text: str) -> str:
        prompt = super().build_prompt(passage_id, passage_text)
        return prompt + "\n\n" + self.note if self.note else prompt


class ApplicabilityAgentV3(ApplicabilityAgentV2):
    """ApplicabilityAgentV2 with one retry of a split rejected for an obligation word in an IF item."""

    def __init__(self, llm, logger, max_retries: int | None = None, config: dict | None = None, **options):
        """options: the v2 ablation switches (case_events, sub_rules, event_check), passed on unchanged."""
        config = config or load_config()
        super().__init__(llm, logger, max_retries, config, **options)
        self.split_call = SplitCallV3(llm, logger, max_retries)
        self.obligation_retry_note = config["c3_v3"]["obligation_retry_note"]

    def first_look(self, case_id: str, description: str, passage_id: str, passage_text: str) -> dict:
        """v2's first look; if it gives "Split invalid", v2's first look once more with the note in the split prompt."""
        record = super().first_look(case_id, description, passage_id, passage_text)
        if record["label"] != SPLIT_INVALID:
            return record
        rejected = {"split": record["split"], "rejected_if": record["rejected_if"]}
        self.split_call.note = self.obligation_retry_note
        try:
            record = super().first_look(case_id, description, passage_id, passage_text)
        finally:
            self.split_call.note = None
        record["obligation_retry"] = rejected
        return record
