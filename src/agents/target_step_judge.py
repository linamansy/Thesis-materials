"""TargetStepJudge: EVALUATION only (final run). Not part of C1, C2 or C3.

Why it exists: each variant of data/final_cases adds one sentence that triggers a legal rule, and key.json names the
step that rule needs (expected_step). The question is whether a generated model contains that step. The task matcher
(label embeddings, threshold 0.75) cannot answer it: the correct step is often written in other words (smoke run,
case 01.1: "Provide GDPR privacy information" scored 0.41 against the expected step, wrong tasks 0.63).

What it sees: ONLY the task names of one generated model and the expected step. Never the condition, the knowledge
block, the description or the reference model, so it cannot favour a condition.
Model: the silver annotator's model (config.yaml silver section: openai/gpt-oss-120b on Groq, temperature 0), which is
not the generator (gpt-6-luna) and not a mediation agent. The answer is AI-made: Lina checks a sample by hand.
"""

from pydantic import BaseModel, Field

from src.agents.base_agent import BaseAgent


class TargetStepOutput(BaseModel):
    present: bool = Field(description="true if at least one task performs the expected step")
    task: str | None = Field(default=None, description="The name of that task, copied exactly from the list; or null")
    reason: str = Field(description="One short sentence")


class TargetStepJudge(BaseAgent):
    output_schema = TargetStepOutput

    def build_prompt(self, expected_step: str, tasks: list[str]) -> str:
        listed = "\n".join(f"- {t}" for t in tasks) if tasks else "(no tasks)"
        return self.template.format(schema=self.schema_text(), expected_step=expected_step.strip(), tasks=listed)
