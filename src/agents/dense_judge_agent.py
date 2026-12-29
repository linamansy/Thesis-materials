"""DenseJudgeAgent: version J of the retrieval test (docs/prereg_dense_judge_16nov.md section 3, point 3).

For ONE process step, the model gets the step and the passages that dense search found for it (up to 20, id and full
law text), and returns which of them apply to the step: 0 to 3 passage ids, each with a one-line reason. The fixed
prompt is prompts/dense_rag_judge.txt. The answer is checked by Pydantic (at most 3 choices); an invalid answer is
retried once (BaseAgent). Which ids are kept (only those among the step's candidates) is decided by code in
src/retrieval/dense_judge.py, not here.
"""

from pydantic import BaseModel, Field

from src.agents.base_agent import BaseAgent
from src.config import project_path
from src.retrieval.passage import Passage

JUDGE_PROMPT = "prompts/dense_rag_judge.txt"
MAX_CHOSEN = 3


class Choice(BaseModel):
    passage_id: str = Field(description="The id of a paragraph that applies, exactly as shown in square brackets")
    reason: str = Field(description="One short sentence: why this paragraph applies to the step")


class JudgeOutput(BaseModel):
    chosen: list[Choice] = Field(max_length=MAX_CHOSEN,
                                 description="The paragraphs that apply to this step (0 to 3); empty if none applies")


class DenseJudgeAgent(BaseAgent):
    output_schema = JudgeOutput
    json_format = True

    def __init__(self, llm, logger, max_retries: int | None = None, template_path=None):
        super().__init__(llm, logger, max_retries, template_path=template_path or project_path(JUDGE_PROMPT))

    def build_prompt(self, step: dict, candidates: list[Passage]) -> str:
        paragraphs = "\n\n".join(f"[{p.id}] {p.text}" for p in candidates)
        return self.template.format(schema=self.schema_text(), actor=step.get("actor") or "(not stated)",
                                    activity=step.get("activity") or "(not stated)",
                                    data_or_object=step.get("data_or_object") or "(none)",
                                    quote=step["quote"].strip(), paragraphs=paragraphs)
