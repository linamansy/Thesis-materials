"""RequirementAgentS: the transformation step of the split mediation (docs/prereg_mediation_s_20nov.md).

It runs once per process, only if at least one paragraph applies or may apply. It gets the numbered description and,
for each such paragraph, the id, the decision ("applies" with the sentence that shows it, or "may apply" with the open
condition) and the law text, and writes what the business must do under that paragraph in this process: one or two
plain sentences. Paragraphs that do not apply never reach it. The checks on its sentences (length, no instructions to
the generator, does not start with "if") are code, in src/orchestrator_s.py.

The fixed prompt is prompts/requirement_prompt_s.txt (SHA-256 in config.yaml mediation_s). An invalid answer is retried once.
"""

from pydantic import BaseModel, Field

from src.agents.base_agent import BaseAgent
from src.config import project_path

REQUIREMENT_PROMPT = "prompts/requirement_prompt_s.txt"


class RequirementItem(BaseModel):
    passage_id: str = Field(description='The id exactly as written after "ID:"')
    requirement: str = Field(description="What the business must do under this paragraph, one or two plain sentences")


class RequirementOutputS(BaseModel):
    requirements: list[RequirementItem] = Field(description="One entry for every law paragraph")


class RequirementAgentS(BaseAgent):
    output_schema = RequirementOutputS
    json_format = True

    def __init__(self, llm, logger, max_retries: int | None = None, template_path=None):
        super().__init__(llm, logger, max_retries, template_path=template_path or project_path(REQUIREMENT_PROMPT))

    def build_prompt(self, sentences: list[str], items: list[dict]) -> str:
        """items: one dict per paragraph (in retrieval order): passage (Passage), label, sentence (number or None),
        missing (the open condition or "")."""
        description = "\n".join(f"{i}. {s}" for i, s in enumerate(sentences, start=1))
        blocks = []
        for it in items:
            if it["label"] == "applies":
                line = f"Decision: applies (sentence {it['sentence']})"
            elif it["missing"]:
                line = f"Decision: may apply (not confirmed: {it['missing']})"
            else:
                line = "Decision: may apply"
            blocks.append(f"ID: {it['passage'].id}\n{line}\n{it['passage'].text}")
        return (self.template.replace("{schema}", self.schema_text())
                .replace("{description}", description)
                .replace("{paragraphs}", "\n\n".join(blocks)))
