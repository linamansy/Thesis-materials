"""LegalQuestionAgent: step 2 of version J2 (docs/prereg_dense_j2_17nov.md section 3).

The model gets the numbered sentences of ONE process description (no law text, no answer key) and writes, for each
sentence, up to 2 legal issues it raises, in the wording a law would use (1st: the most specific duty or right;
2nd optional), or none. These lines are later used as search queries, so the search compares law wording with law
wording instead of business wording with law wording.

The fixed prompt is prompts/dense_rag_j2_questions.txt (pre-registered SHA-256). Its only placeholder is
{numbered}; it is filled with str.replace because the prompt itself contains a JSON example with braces.
The answer is checked by Pydantic (at most 2 issues per sentence); an invalid answer is retried once (BaseAgent).
"""

from pydantic import BaseModel, Field

from src.agents.base_agent import BaseAgent
from src.config import project_path

QUESTIONS_PROMPT = "prompts/dense_rag_j2_questions.txt"
MAX_ISSUES = 2


class SentenceIssues(BaseModel):
    n: int = Field(description="The sentence number")
    issues: list[str] = Field(default_factory=list, max_length=MAX_ISSUES,
                              description="Up to 2 legal issues of this sentence; empty if none")


class LegalQuestionOutput(BaseModel):
    lines: list[SentenceIssues] = Field(description="One entry per numbered sentence, in order")


class LegalQuestionAgent(BaseAgent):
    output_schema = LegalQuestionOutput
    json_format = True

    def __init__(self, llm, logger, max_retries: int | None = None, template_path=None):
        super().__init__(llm, logger, max_retries, template_path=template_path or project_path(QUESTIONS_PROMPT))

    def build_prompt(self, sentences: list[str]) -> str:
        numbered = "\n".join(f"{i}. {s}" for i, s in enumerate(sentences, start=1))
        return self.template.replace("{numbered}", numbered)
