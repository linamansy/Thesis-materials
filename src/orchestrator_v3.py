"""OrchestratorV3: C3 v3 for Study 2 Part B (docs/C3_V3_RULES.md, accepted 8 Nov 2026).

The v2 orchestrator (src/orchestrator_v2.py), unchanged, run with ApplicabilityAgentV3 (one split retry after an
obligation word in an IF item, src/agents/applicability_agent_v3.py). The only other difference: the audit trail
file says "c3_version": "v3".
"""

import json

from src.agents.applicability_agent_v3 import ApplicabilityAgentV3
from src.orchestrator_v2 import OrchestratorV2


class OrchestratorV3(OrchestratorV2):
    """OrchestratorV2 that requires ApplicabilityAgentV3 and marks its audit trail as v3."""

    def __init__(self, relevance_agent, applicability_agent, requirement_agent, frozen_cases, output_dir,
                 block_template, no_knowledge_text):
        if not isinstance(applicability_agent, ApplicabilityAgentV3):
            raise TypeError("OrchestratorV3 needs an ApplicabilityAgentV3")
        super().__init__(relevance_agent, applicability_agent, requirement_agent, frozen_cases, output_dir,
                         block_template, no_knowledge_text)

    def mediate_case(self, case_id: str, description: str) -> dict:
        """As OrchestratorV2.mediate_case, with "c3_version": "v3"."""
        if case_id not in self.frozen_cases:
            raise KeyError(f"case {case_id} is missing from the frozen retrieval file")
        path = self.output_dir / f"{case_id}.json"
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8"))

        passages = sorted(self.frozen_cases[case_id]["passages"], key=lambda p: p["rank"])
        records = [self.mediate_passage(case_id, description, p, passages) for p in passages]
        result = {"case_id": case_id, "c3_version": "v3", "passages": records,
                  "knowledge_block": self.knowledge_block(records)}

        self.output_dir.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
        return result
