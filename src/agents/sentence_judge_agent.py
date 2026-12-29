"""SentenceJudgeAgent: the judge of version J3 (docs/prereg_fvg_combined_18nov.md section 3).

J3 is J2 with a different judge only. J2's judge (src/agents/case_judge_agent.py) reads the whole description and
picks 0-10 paragraphs for the case; on FV-F it twice picked laws of the base process instead of the law of the added
sentence. This judge goes through the description SENTENCE BY SENTENCE: for every numbered sentence it names 0-2
paragraphs that apply because of that sentence. Each candidate paragraph is shown with the sentences whose legal
questions found it ("Found for sentences: 1, 3"), but any candidate may be chosen for any sentence.

The fixed prompt is prompts/dense_rag_j3_judge.txt (pre-registered SHA-256). The answer is checked by Pydantic (at
most 2 choices per sentence); an invalid answer is retried once (BaseAgent). Which ids are kept (only candidates,
after the bracket rule; at most 10 per case) is decided by code in src/retrieval/sentence_judge.py, not here.
"""

from pydantic import BaseModel, Field

from src.agents.base_agent import BaseAgent
from src.config import project_path
from src.retrieval.passage import Passage

SENTENCE_JUDGE_PROMPT = "prompts/dense_rag_j3_judge.txt"
MAX_PER_SENTENCE = 2


class SentenceChoice(BaseModel):
    passage_id: str = Field(description='The id of a paragraph that applies, exactly as written after "ID:"')
    reason: str = Field(description="One short sentence: why it applies, naming the part of the sentence")


class SentenceAnswer(BaseModel):
    n: int = Field(description="The number of the sentence")
    chosen: list[SentenceChoice] = Field(max_length=MAX_PER_SENTENCE,
                                         description="The paragraphs that clearly apply because of this sentence "
                                                     "(0 to 2); empty if none applies")


class SentenceJudgeOutput(BaseModel):
    sentences: list[SentenceAnswer] = Field(description="One entry for every sentence, in order")


class SentenceJudgeAgent(BaseAgent):
    output_schema = SentenceJudgeOutput
    json_format = True

    def __init__(self, llm, logger, max_retries: int | None = None, template_path=None):
        super().__init__(llm, logger, max_retries,
                         template_path=template_path or project_path(SENTENCE_JUDGE_PROMPT))

    def build_prompt(self, sentences: list[str], candidates: list[tuple[Passage, list[int]]]) -> str:
        """sentences: numbered from 1; candidates: (passage, sentence numbers it was found for), best score first."""
        numbered = "\n".join(f"{n}. {s}" for n, s in enumerate(sentences, start=1))
        paragraphs = "\n\n".join(f"ID: {p.id}\nFound for sentences: {', '.join(str(n) for n in found)}\n{p.text}"
                                 for p, found in candidates)
        return (self.template.replace("{schema}", self.schema_text())
                .replace("{sentences}", numbered)
                .replace("{paragraphs}", paragraphs))
