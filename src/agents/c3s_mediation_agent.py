"""C3sMediationAgent: the one model call of the simple mediation C3s (docs/prereg_mediation_simple_18nov.md).

The model gets the process description with numbered sentences and the law paragraphs retrieval found (each written
as "ID: <id>" followed by the full law text), and answers for EACH paragraph: applies / may apply / does not apply,
the sentence number and key fact (for "applies"), the open condition (for "may apply"), what the business must do,
and a short reason. Everything after the answer (the five checks, the knowledge block) is code, in
src/mediation/c3s_checks.py and src/mediation/c3s_block.py.

The fixed prompt is prompts/c3s_mediation.txt (pre-registered SHA-256, checked by the runner). Its placeholders
{schema}, {description} and {paragraphs} are filled with str.replace. The answer is checked by Pydantic; an invalid
answer is retried once (BaseAgent).
"""

from typing import Literal

from pydantic import BaseModel, Field, field_validator

from src.agents.base_agent import BaseAgent
from src.config import project_path
from src.retrieval.passage import Passage

C3S_PROMPT = "prompts/c3s_mediation.txt"
LABELS = ("applies", "may apply", "does not apply")


class ParagraphJudgement(BaseModel):
    passage_id: str = Field(description='The id exactly as written after "ID:"')
    label: Literal["applies", "may apply", "does not apply"]
    sentence: int | None = Field(default=None, description='For "applies": the number of the sentence')
    key_fact: str = Field(default="", description='For "applies": a few words copied from that sentence')
    missing: str = Field(default="", description='For "may apply": the condition not confirmed, a clause after "if"')
    requirement: str = Field(default="", description="For applies / may apply: what the business must do")
    reason: str = Field(default="", description="One short sentence")

    @field_validator("sentence", mode="before")
    @classmethod
    def empty_is_none(cls, value):
        return None if value in ("", None) else value

    @field_validator("label", mode="before")
    @classmethod
    def plain_label(cls, value):
        return value.strip().lower() if isinstance(value, str) else value


class C3sOutput(BaseModel):
    paragraphs: list[ParagraphJudgement] = Field(description="One entry for every law paragraph")


class C3sMediationAgent(BaseAgent):
    output_schema = C3sOutput
    json_format = True

    def __init__(self, llm, logger, max_retries: int | None = None, template_path=None):
        super().__init__(llm, logger, max_retries, template_path=template_path or project_path(C3S_PROMPT))

    def build_prompt(self, sentences: list[str], passages: list[Passage]) -> str:
        description = "\n".join(f"{i}. {s}" for i, s in enumerate(sentences, start=1))
        paragraphs = "\n\n".join(f"ID: {p.id}\n{p.text}" for p in passages)
        return (self.template.replace("{schema}", self.schema_text())
                .replace("{description}", description)
                .replace("{paragraphs}", paragraphs))
