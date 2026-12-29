"""Enrichment lines for dense RAG arm E (docs/prereg_dense_rag_16nov.md section 4).

For every passage of the corpus an LLM writes ONE line "Applies when a business process: ...", in everyday business
wording, so the passage can be found by process descriptions. The line is used for SEARCH only: the text given to
C2/C3 is always the original law text.

  EnrichmentWriter   one call per passage (fixed prompt, temperature from config), the model sees only the passage
                     text. Every call (prompt, raw answer, model the API reports, finish reason, tokens) is saved to a
                     call log. A passage already in the lines file is skipped, so a stopped run can be resumed.
  check_line         a line is valid if it is one line, starts with the prefix, has text after it and at most
                     MAX_WORDS words. Invalid lines are kept but flagged; the manifest (and so arm E) needs all valid.
  write_manifest     written only when every passage has one valid line: SHA-256 of the lines file and the prompt,
                     model, temperature, models reported by the API, tokens.
  load_enrichment    {passage id: line} for arm E, only after the lines file matches its manifest and every passage of
                     the corpus has a line whose passage text is unchanged.

Tests pass a fake client (THESIS_FORCE_MOCK=1): the real API is never called in tests.
"""

import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

from src.config import FORCE_MOCK_VARIABLE
from src.retrieval.embedding_cache import file_sha256, text_sha256
from src.retrieval.passage import Passage

PREFIX = "Applies when a business process: "
MAX_WORDS = 60   # the prompt asks for at most 40 words; a little room before a line counts as invalid


def check_line(line: str) -> str | None:
    """None if the line is valid, else the reason."""
    if "\n" in line.strip():
        return "more than one line"
    if not line.startswith(PREFIX):
        return "does not start with the prefix"
    if not line[len(PREFIX):].strip():
        return "nothing after the prefix"
    if len(line.split()) > MAX_WORDS:
        return f"more than {MAX_WORDS} words"
    return None


LOOSE_OPENING = "Applies when "
PREFIX_RULE = "prefix rule: opening 'Applies when ' replaced by the exact prefix, rest of the model's text unchanged"


def fix_prefix(lines_path: Path) -> list[dict]:
    """The one generic correction allowed before any test run (prereg section 4, Lina 16 Nov 2026): a line that is
    invalid ONLY because it starts with "Applies when " instead of the exact PREFIX gets that opening replaced; the
    rest of the model's text stays word for word. The original line is kept in the record ("original_line",
    "corrected_by"). Every other line, valid or invalid for another reason, is not touched.
    Returns the corrected records. The lines file is rewritten (same order)."""
    records = read_lines(lines_path)
    corrected = []
    for r in records:
        if r["valid"] or not r["line"].startswith(LOOSE_OPENING) or r["line"].startswith(PREFIX):
            continue
        new_line = PREFIX + r["line"][len(LOOSE_OPENING):]
        if check_line(new_line) is not None:
            continue   # still invalid for another reason: left for Lina
        r.update({"original_line": r["line"], "line": new_line, "valid": True, "invalid_reason": None,
                  "corrected_by": PREFIX_RULE})
        corrected.append(r)
    if corrected:
        Path(lines_path).write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records),
                                    encoding="utf-8", newline="\n")
    return corrected


def read_lines(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


def append_json(path: Path, record: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")


class EnrichmentWriter:
    def __init__(self, model: str, temperature: float | None, prompt_path: Path, lines_path: Path, call_log: Path,
                 client=None):
        if client is None:
            if os.environ.get(FORCE_MOCK_VARIABLE) == "1":
                raise RuntimeError("tests must pass a fake client; the real OpenAI API is never called in tests")
            if not os.environ.get("OPENAI_API_KEY"):
                raise RuntimeError("environment variable OPENAI_API_KEY is not set")
            from openai import OpenAI
            client = OpenAI()
        self.model = model
        self.temperature = temperature
        self.template = Path(prompt_path).read_text(encoding="utf-8")
        self.prompt_sha256 = file_sha256(Path(prompt_path))
        self.lines_path = Path(lines_path)
        self.call_log = Path(call_log)
        self.client = client

    def prompt(self, passage: Passage) -> str:
        return self.template.replace("{passage_text}", passage.text)

    def write(self, passages: list[Passage]) -> dict:
        """Write the missing lines; return {"written", "skipped", "invalid": {passage id: reason}}."""
        done = {r["passage_id"] for r in read_lines(self.lines_path)}
        written, invalid = 0, {}
        for passage in passages:
            if passage.id in done:
                continue
            prompt = self.prompt(passage)
            started = time.perf_counter()
            request = {"model": self.model, "messages": [{"role": "user", "content": prompt}]}
            if self.temperature is not None:   # None = not sent: the model's default temperature
                request["temperature"] = self.temperature
            response = self.client.chat.completions.create(**request)
            seconds = time.perf_counter() - started
            choice = response.choices[0]
            raw = choice.message.content or ""
            line = " ".join(raw.split())   # stored on one line; a multi-line answer stays flagged as invalid
            reason = check_line(raw.strip())
            usage = getattr(response, "usage", None)
            tokens = {"prompt_tokens": getattr(usage, "prompt_tokens", None),
                      "completion_tokens": getattr(usage, "completion_tokens", None),
                      "total_tokens": getattr(usage, "total_tokens", None)}
            append_json(self.call_log, {"time": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                                        "passage_id": passage.id, "model": self.model,
                                        "response_model": response.model, "temperature": self.temperature,
                                        "prompt": prompt, "raw_output": raw, "finish_reason": choice.finish_reason,
                                        **tokens, "seconds": round(seconds, 3)})
            append_json(self.lines_path, {"passage_id": passage.id, "passage_sha256": text_sha256(passage.text),
                                          "line": line, "valid": reason is None, "invalid_reason": reason,
                                          "response_model": response.model, "finish_reason": choice.finish_reason,
                                          "prompt_sha256": self.prompt_sha256, **tokens})
            written += 1
            if reason:
                invalid[passage.id] = reason
        for record in read_lines(self.lines_path):
            if not record["valid"]:
                invalid[record["passage_id"]] = record["invalid_reason"]
        return {"written": written, "skipped": len(done), "invalid": invalid}


def write_manifest(lines_path: Path, manifest_path: Path, passages: list[Passage], model: str, temperature: float,
                   prompt_path: Path) -> dict:
    """Write the manifest only if every passage has exactly one valid line. Raises ValueError otherwise."""
    if manifest_path.exists():
        raise FileExistsError(f"{manifest_path} exists; a frozen enrichment is never overwritten")
    records = read_lines(lines_path)
    by_id = {}
    for r in records:
        if r["passage_id"] in by_id:
            raise ValueError(f"two lines for {r['passage_id']}")
        by_id[r["passage_id"]] = r
    missing = [p.id for p in passages if p.id not in by_id]
    invalid = {i: r["invalid_reason"] for i, r in by_id.items() if not r["valid"]}
    if missing or invalid:
        raise ValueError(f"not frozen: {len(missing)} passages without a line {missing[:5]}, invalid {invalid}")
    prompt_shas = {r["prompt_sha256"] for r in records}
    if prompt_shas != {file_sha256(Path(prompt_path))}:
        raise ValueError(f"lines were written with another prompt: {prompt_shas}")
    manifest = {"description": "Frozen enrichment lines for dense RAG arm E (search only); never changed.",
                "file": str(lines_path).replace("\\", "/"), "sha256": file_sha256(lines_path),
                "n_lines": len(records), "model": model, "temperature": temperature,
                "response_models": sorted({r["response_model"] for r in records}),
                "prompt_file": str(prompt_path).replace("\\", "/"), "prompt_sha256": file_sha256(Path(prompt_path)),
                "total_tokens": sum(r.get("total_tokens") or 0 for r in records),
                "corrected": {r["passage_id"]: r["corrected_by"] for r in records if r.get("corrected_by")},
                "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


def load_enrichment(lines_path: Path, manifest_path: Path, passages: list[Passage]) -> dict[str, str]:
    """{passage id: line} after every check (see module docstring). Raises ValueError if anything differs."""
    manifest = json.loads(Path(manifest_path).read_text(encoding="utf-8"))
    if file_sha256(Path(lines_path)) != manifest["sha256"]:
        raise ValueError(f"{lines_path} differs from its manifest")
    records = {r["passage_id"]: r for r in read_lines(Path(lines_path))}
    lines = {}
    for p in passages:
        r = records.get(p.id)
        if r is None or not r["valid"]:
            raise ValueError(f"no valid enrichment line for {p.id}")
        if r["passage_sha256"] != text_sha256(p.text):
            raise ValueError(f"the passage text of {p.id} changed since its line was written")
        lines[p.id] = r["line"]
    return lines
