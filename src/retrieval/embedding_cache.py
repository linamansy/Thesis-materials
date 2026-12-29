"""EmbeddingCache: every embedding vector saved to a file, found again by the SHA-256 of its text (dense RAG).

Why: text-embedding-3-large has no dated snapshot, so the same text could get a slightly different vector later.
Each vector is therefore computed ONCE and saved; every later run reads the saved vector instead of calling the API.

File: one JSON line per text, append only (an existing line is never changed):
    {"text_sha256": SHA-256 of the UTF-8 text, "model": model name, "dimensions": length of the vector,
     "vector_b64": the vector as float32 bytes in base64, "vector_sha256": SHA-256 of those bytes}
One file per model and dimension setting, so vectors of different models can never be mixed.
"""

import base64
import hashlib
import json
from pathlib import Path

import numpy as np


def text_sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class EmbeddingCache:
    def __init__(self, path: Path, model: str):
        self.path = Path(path)
        self.model = model
        self.vectors: dict[str, np.ndarray] = {}
        if self.path.exists():
            for line in self.path.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    self._load_line(json.loads(line))

    def _load_line(self, record: dict) -> None:
        if record["model"] != self.model:
            raise ValueError(f"{self.path} holds a vector of {record['model']}, expected {self.model}")
        data = base64.b64decode(record["vector_b64"])
        if hashlib.sha256(data).hexdigest() != record["vector_sha256"]:
            raise ValueError(f"{self.path}: vector of text {record['text_sha256']} does not match its SHA-256")
        self.vectors[record["text_sha256"]] = np.frombuffer(data, dtype=np.float32).copy()

    def get(self, text: str) -> np.ndarray | None:
        return self.vectors.get(text_sha256(text))

    def add(self, text: str, vector) -> None:
        """Save a new vector (appended to the file). A text that is already cached is refused."""
        key = text_sha256(text)
        if key in self.vectors:
            raise ValueError(f"text {key} is already cached; a cached vector is never replaced")
        data = np.asarray(vector, dtype=np.float32).tobytes()
        record = {"text_sha256": key, "model": self.model, "dimensions": len(vector),
                  "vector_b64": base64.b64encode(data).decode("ascii"),
                  "vector_sha256": hashlib.sha256(data).hexdigest()}
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.path, "a", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(record) + "\n")
        self.vectors[key] = np.frombuffer(data, dtype=np.float32).copy()

    def __len__(self) -> int:
        return len(self.vectors)
