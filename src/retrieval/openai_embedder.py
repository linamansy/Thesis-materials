"""OpenAIEmbedder: turns texts into vectors with an OpenAI embedding model (dense RAG), through the EmbeddingCache.

  - A text that is already in the cache is never sent to the API again.
  - The other texts are sent in batches; each new vector is saved to the cache at once.
  - Every API batch is written to a usage log (JSON lines: time, model, number of texts, tokens, seconds), so the
    token count and cost can be reported from files, never estimated.
  - The API key is read ONLY from the environment variable OPENAI_API_KEY (by the OpenAI client); it is never
    printed, logged or saved.
  - Tests (THESIS_FORCE_MOCK=1) must pass their own fake client; without one, the class refuses to start, so a test
    can never call the real API.

All vectors are returned normalised to length 1, so a dot product is the cosine similarity.
"""

import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from src.config import FORCE_MOCK_VARIABLE
from src.retrieval.embedding_cache import EmbeddingCache

KEY_VARIABLE = "OPENAI_API_KEY"


def normalise(matrix: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    return matrix / norms


class OpenAIEmbedder:
    def __init__(self, model: str, cache: EmbeddingCache, batch_size: int = 100, dimensions: int | None = None,
                 usage_log: Path | None = None, client=None):
        if cache.model != model:
            raise ValueError(f"cache is for {cache.model}, embedder for {model}")
        if client is None:
            if os.environ.get(FORCE_MOCK_VARIABLE) == "1":
                raise RuntimeError("tests must pass a fake client; the real OpenAI API is never called in tests")
            if not os.environ.get(KEY_VARIABLE):
                raise RuntimeError(f"environment variable {KEY_VARIABLE} is not set")
            from openai import OpenAI
            client = OpenAI()   # reads OPENAI_API_KEY from the environment
        self.model = model
        self.cache = cache
        self.batch_size = batch_size
        self.dimensions = dimensions
        self.usage_log = Path(usage_log) if usage_log else None
        self.client = client
        self.api_tokens = 0     # tokens sent to the API by this object (cache hits cost nothing)
        self.api_texts = 0

    def embed(self, texts: list[str]) -> np.ndarray:
        """One normalised vector per text, in the same order."""
        missing = list(dict.fromkeys(t for t in texts if self.cache.get(t) is None))
        for start in range(0, len(missing), self.batch_size):
            self._embed_batch(missing[start:start + self.batch_size])
        return normalise(np.vstack([self.cache.get(t) for t in texts]).astype(np.float64)) if texts \
            else np.zeros((0, 0))

    def _embed_batch(self, batch: list[str]) -> None:
        kwargs = {"model": self.model, "input": batch}
        if self.dimensions:
            kwargs["dimensions"] = self.dimensions
        started = time.perf_counter()
        response = self.client.embeddings.create(**kwargs)
        seconds = time.perf_counter() - started
        vectors = sorted(response.data, key=lambda d: d.index)
        if len(vectors) != len(batch):
            raise RuntimeError(f"asked for {len(batch)} vectors, got {len(vectors)}")
        for text, item in zip(batch, vectors):
            self.cache.add(text, item.embedding)
        tokens = response.usage.total_tokens
        self.api_tokens += tokens
        self.api_texts += len(batch)
        if self.usage_log:
            self.usage_log.parent.mkdir(parents=True, exist_ok=True)
            record = {"time": datetime.now(timezone.utc).isoformat(timespec="seconds"), "model": self.model,
                      "response_model": response.model, "n_texts": len(batch), "total_tokens": tokens,
                      "seconds": round(seconds, 3)}
            with open(self.usage_log, "a", encoding="utf-8", newline="\n") as f:
                f.write(json.dumps(record) + "\n")
