"""OpenAILLM: calls an OpenAI chat model directly (official openai package). Added 16 Nov 2026 on branch
retrieval-dense-rag for the "OpenAI for the whole pipeline" experiment (docs/FIX_LOG.md); used only where a script
asks for it (src/freeze_sr.py --llm openai). Nothing of the qwen3/Ollama path uses it.

  - The key is read only from the environment variable OPENAI_API_KEY (the scripts load the project's .env first);
    it never appears in code, logs or files.
  - Every request: model, temperature, seed and max_completion_tokens from config.yaml openai_llm; reasoning_effort
    only if it is set there. For an agent with a JSON schema (BaseAgent.format_schema) the answer is asked for as
    a JSON object (response_format json_object); the schema itself is in the prompt and checked by Pydantic.
  - After every answer: the exact model the API reports (last_response_model), the finish reason (STOP /
    MAX_TOKENS), the tokens (last_usage, summed in total_tokens). OpenAI models have no file digest: model_digest
    stays None and the reported model name is what identifies the model.
  - Errors: the openai package retries rate limits, server errors and timeouts itself (openai_llm.api_max_retries).
    Any error left after that, and every request error (e.g. a refused temperature), ends in LLMUnavailableError:
    the run stops without recording a result. Nothing is changed on its own.
  - Tests pass a fake client; with THESIS_FORCE_MOCK=1 and no client the class refuses to start.
"""

import os

from src.config import FORCE_MOCK_VARIABLE
from src.llm.base_llm import LLMClient, LLMUnavailableError

FINISH_REASONS = {"stop": "STOP", "length": "MAX_TOKENS"}


class OpenAILLM(LLMClient):
    accepts_format_schema = True   # format_schema -> response_format json_object

    def __init__(self, model: str, temperature: float | None, seed: int | None, max_completion_tokens: int,
                 reasoning_effort: str | None = None, timeout_seconds: float = 300, api_max_retries: int = 5,
                 client=None):
        super().__init__(model=model, temperature=temperature)
        self.seed = seed
        self.max_completion_tokens = max_completion_tokens
        self.reasoning_effort = reasoning_effort
        self.last_usage: dict | None = None
        self.total_tokens = 0
        self.calls = 0
        if client is None:
            if os.environ.get(FORCE_MOCK_VARIABLE) == "1":
                raise RuntimeError("tests must pass a fake client; the real OpenAI API is never called in tests")
            if not os.environ.get("OPENAI_API_KEY"):
                raise RuntimeError("environment variable OPENAI_API_KEY is not set")
            from openai import OpenAI
            client = OpenAI(timeout=timeout_seconds, max_retries=api_max_retries)
        self.client = client

    @classmethod
    def from_config(cls, config: dict, client=None) -> "OpenAILLM":
        s = config["openai_llm"]
        return cls(s["model"], s["temperature"], s["seed"], s["max_completion_tokens"], s.get("reasoning_effort"),
                   s["timeout_seconds"], s["api_max_retries"], client=client)

    def request(self, prompt: str, json_object: bool) -> dict:
        """The exact request sent for every call."""
        body = {"model": self.model, "messages": [{"role": "user", "content": prompt}],
                "max_completion_tokens": self.max_completion_tokens}
        if self.temperature is not None:
            body["temperature"] = self.temperature
        if self.seed is not None:
            body["seed"] = self.seed
        if self.reasoning_effort:
            body["reasoning_effort"] = self.reasoning_effort
        if json_object:
            body["response_format"] = {"type": "json_object"}
        return body

    def complete(self, prompt: str, format_schema: dict | None = None) -> str:
        try:
            response = self.client.chat.completions.create(**self.request(prompt, format_schema is not None))
        except Exception as e:   # anything the package did not solve by its own retries stops the run
            raise LLMUnavailableError(f"OpenAI API error ({type(e).__name__}): {str(e)[:500]}") from e
        choice = response.choices[0]
        self.last_response_model = response.model
        reason = choice.finish_reason
        self.last_finish_reason = FINISH_REASONS.get(reason, reason.upper() if reason else None)
        self.last_reasoning = None
        usage = getattr(response, "usage", None)
        self.last_usage = {"prompt_tokens": getattr(usage, "prompt_tokens", None),
                           "completion_tokens": getattr(usage, "completion_tokens", None),
                           "total_tokens": getattr(usage, "total_tokens", None)}
        self.total_tokens += self.last_usage["total_tokens"] or 0
        self.calls += 1
        return choice.message.content or ""
