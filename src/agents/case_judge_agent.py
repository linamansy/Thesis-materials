"""CaseJudgeAgent: step 4 of version J2 (docs/prereg_dense_j2_17nov.md section 3).

The model gets the WHOLE process description and all candidate paragraphs that the legal-question search found for
it (each written as "ID: <id>" followed by the full law text, best score first), and returns which of them clearly
apply: 0 to 10 ids, each with a one-line reason. Unlike J's judge (one call per step, src/agents/dense_judge_agent.py),
it is called once per case, so it always sees the whole situation.

The fixed prompt is prompts/dense_rag_j2_judge.txt (pre-registered SHA-256). The answer is checked by Pydantic (at
most 10 choices); an invalid answer is retried once (BaseAgent). Which ids are kept (only those among the candidates,
after the bracket rule) is decided by code in src/retrieval/legal_question_judge.py, not here.
"""

from pydantic import BaseModel, Field

from src.agents.base_agent import BaseAgent
from src.config import project_path
from src.retrieval.passage import Passage

CASE_JUDGE_PROMPT = "prompts/dense_rag_j2_judge.txt"
MAX_CHOSEN = 10


class CaseChoice(BaseModel):
    passage_id: str = Field(description='The id of a paragraph that applies, exactly as written after "ID:"')
    reason: str = Field(description="One short sentence: why it applies, naming the part of the description")


class CaseJudgeOutput(BaseModel):
    chosen: list[CaseChoice] = Field(max_length=MAX_CHOSEN,
                                     description="The paragraphs that clearly apply (0 to 10); empty if none applies")


class CaseJudgeAgent(BaseAgent):
    output_schema = CaseJudgeOutput
    json_format = True

    def __init__(self, llm, logger, max_retries: int | None = None, template_path=None):
        super().__init__(llm, logger, max_retries, template_path=template_path or project_path(CASE_JUDGE_PROMPT))

    def build_prompt(self, description: str, candidates: list[Passage]) -> str:
        paragraphs = "\n\n".join(f"ID: {p.id}\n{p.text}" for p in candidates)
        return (self.template.replace("{schema}", self.schema_text())
                .replace("{description}", description.strip())
                .replace("{paragraphs}", paragraphs))
