"""ReferenceCoverageJudge: EVALUATION only (exploratory coverage score, docs/explore_rq2_rq3_22nov.md).
Not part of C1, C2 or C3.

Why it exists: the label matcher (threshold 0.75) counts a reference step as missing when the generator words it
differently ("Get 3 offers from logistic companies" vs "Invite three logistics companies to make offers" = 0.70).
To measure how much of the reference process a model contains, the steps are compared by meaning.

What it sees: ONLY the numbered steps of the case's base reference model and the numbered task names of one generated
model. Never the condition, the knowledge block or the description, so it cannot favour a condition.
What it answers: for every reference step, the number of the task that performs it, or null.
Model: the target-step judge's model (config.yaml silver section: gpt-oss-120b on Groq, temperature 0). AI-made:
Lina checks a sample of 20 decisions by hand.
"""

from pydantic import BaseModel, Field

from src.agents.base_agent import BaseAgent


class StepAnswer(BaseModel):
    step: int = Field(description="The number of the reference step")
    task: int | None = Field(default=None, description="The number of the task that performs it, or null")
    reason: str = Field(description="One short sentence")


class CoverageOutput(BaseModel):
    steps: list[StepAnswer] = Field(description="One entry for every reference step")


class ReferenceCoverageJudge(BaseAgent):
    output_schema = CoverageOutput

    def build_prompt(self, steps: list[str], tasks: list[str]) -> str:
        numbered = lambda items: "\n".join(f"{n}. {t}" for n, t in enumerate(items, start=1)) or "(none)"
        return self.template.format(schema=self.schema_text(), steps=numbered(steps), tasks=numbered(tasks))
