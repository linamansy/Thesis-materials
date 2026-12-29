"""LegalTaskClassifier: EVALUATION only (exploratory base-process score, docs/explore_base_process_22nov.md).
Not part of C1, C2 or C3.

Why it exists: the PMo reference models have no legal steps, so plain F1 counts every legal task as an error. To score
the NORMAL process on its own, the legal tasks of a generated model must be set aside, with the same rule for C1, C2
and C3. The knowledge-traceable flag cannot do this (never computed for C1, errs both ways; FIX_LOG M63).

What it sees: ONLY the numbered task names of one generated model. Never the condition, the knowledge block, the
description or the reference model, so it cannot favour a condition.
What it answers: the numbers of the tasks that are legal steps, each with a short reason. Unlisted tasks are normal.
Model: the target-step judge's model (config.yaml silver section: gpt-oss-120b on Groq, temperature 0). AI-made:
Lina checks a sample of 20 decisions by hand.
"""

from pydantic import BaseModel, Field

from src.agents.base_agent import BaseAgent


class LegalStep(BaseModel):
    number: int = Field(description="The number of the task in the list")
    reason: str = Field(description="One short sentence: which legal duty or right the task meets")


class LegalTaskOutput(BaseModel):
    legal_steps: list[LegalStep] = Field(description="The tasks that are legal steps; empty if none")


class LegalTaskClassifier(BaseAgent):
    output_schema = LegalTaskOutput

    def build_prompt(self, tasks: list[str]) -> str:
        listed = "\n".join(f"{n}. {t}" for n, t in enumerate(tasks, start=1)) if tasks else "(no tasks)"
        return self.template.format(schema=self.schema_text(), tasks=listed)
