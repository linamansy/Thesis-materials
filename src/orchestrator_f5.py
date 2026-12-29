"""OrchestratorF5: C3 v2 with build fix F5, the requirement retry (src/agents/requirement_agent_f5.py), default OFF.

The v2 orchestrator (src/orchestrator_v2.py), unchanged, run with RequirementAgentF5. Labels, resolver, knowledge block
and sub-rules are inherited. The only other difference: the audit trail file also says "requirement_retry": true (it
keeps "c3_version": "v2", because every v2 prompt, schema and check is unchanged).
"""

import json

from src.agents.requirement_agent_f5 import RequirementAgentF5
from src.orchestrator_v2 import OrchestratorV2


class OrchestratorF5(OrchestratorV2):
    """OrchestratorV2 that requires RequirementAgentF5 and marks its audit trail."""

    def __init__(self, relevance_agent, applicability_agent, requirement_agent, frozen_cases, output_dir,
                 block_template, no_knowledge_text):
        if not isinstance(requirement_agent, RequirementAgentF5):
            raise TypeError("OrchestratorF5 needs a RequirementAgentF5")
        super().__init__(relevance_agent, applicability_agent, requirement_agent, frozen_cases, output_dir,
                         block_template, no_knowledge_text)

    def mediate_case(self, case_id: str, description: str) -> dict:
        """As OrchestratorV2.mediate_case, with "requirement_retry": true."""
        if case_id not in self.frozen_cases:
            raise KeyError(f"case {case_id} is missing from the frozen retrieval file")
        path = self.output_dir / f"{case_id}.json"
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8"))

        passages = sorted(self.frozen_cases[case_id]["passages"], key=lambda p: p["rank"])
        records = [self.mediate_passage(case_id, description, p, passages) for p in passages]
        result = {"case_id": case_id, "c3_version": "v2", "requirement_retry": True, "passages": records,
                  "knowledge_block": self.knowledge_block(records)}

        self.output_dir.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
        return result
