"""ApplicabilityAgentS: the applicability step of the split mediation (docs/prereg_mediation_s_20nov.md).

Same job and same prompt wording as the M2 decider (prompts/c3s_mediation_m2.txt), with one difference: it does NOT
write the requirement. For each law paragraph it answers applies / may apply / does not apply, the sentence number and
key fact (for "applies"), the open condition (for "may apply") and a short reason. The requirement is written by the
next agent (src/agents/requirement_agent_s.py) only for the paragraphs that apply or may apply.

The fixed prompt is prompts/applicability_prompt_s.txt (SHA-256 in config.yaml mediation_s). {schema}, {description} and
{paragraphs} are filled with str.replace, exactly as in C3sMediationAgent. An invalid answer is retried once (BaseAgent).
"""

from typing import Literal

from pydantic import BaseModel, Field, field_validator

from src.agents.base_agent import BaseAgent
from src.config import project_path
from src.retrieval.passage import Passage

APPLICABILITY_PROMPT = "prompts/applicability_prompt_s.txt"


class ParagraphApplicability(BaseModel):
    passage_id: str = Field(description='The id exactly as written after "ID:"')
    label: Literal["applies", "may apply", "does not apply"]
    sentence: int | None = Field(default=None, description='For "applies": the number of the sentence')
    key_fact: str = Field(default="", description='For "applies": a few words copied from that sentence')
    missing: str = Field(default="", description='For "may apply": the condition not confirmed, a clause after "if"')
    reason: str = Field(default="", description="One short sentence")

    @field_validator("sentence", mode="before")
    @classmethod
    def empty_is_none(cls, value):
        return None if value in ("", None) else value

    @field_validator("label", mode="before")
    @classmethod
    def plain_label(cls, value):
        return value.strip().lower() if isinstance(value, str) else value


class ApplicabilityOutputS(BaseModel):
    paragraphs: list[ParagraphApplicability] = Field(description="One entry for every law paragraph")


class ApplicabilityAgentS(BaseAgent):
    output_schema = ApplicabilityOutputS
    json_format = True

    def __init__(self, llm, logger, max_retries: int | None = None, template_path=None):
        super().__init__(llm, logger, max_retries, template_path=template_path or project_path(APPLICABILITY_PROMPT))

    def build_prompt(self, sentences: list[str], passages: list[Passage]) -> str:
        description = "\n".join(f"{i}. {s}" for i, s in enumerate(sentences, start=1))
        paragraphs = "\n\n".join(f"ID: {p.id}\n{p.text}" for p in passages)
        return (self.template.replace("{schema}", self.schema_text())
                .replace("{description}", description)
                .replace("{paragraphs}", paragraphs))
