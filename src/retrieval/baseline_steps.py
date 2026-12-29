"""The search queries of dense RAG, built WITHOUT any model call.

The process steps are reused from the baseline step-router freeze (src/freeze_sr.py stage files,
results/sr_freeze/<UTC time>/<case>.json, key S1.steps), so every arm searches with exactly the same steps.
Most stage folders are not in git, so a folder is only read after its hash matches the one in config.yaml
(dense_rag.step_folders): SHA-256 over, for each <case>.json in name order, the file name and the SHA-256 of the
file after CRLF -> LF (the hash in docs/inventory_dense_rag_16nov.md).

Query modes (which one is used is decided before the test, in the pre-registration):
  quote         one query per step: the step's quote (the description's own words)
  fields        one query per step: actor + activity + data_or_object
  description   one query per case: the whole description
"""

import hashlib
import json
from pathlib import Path

QUERY_MODES = ("quote", "fields", "description")


def stage_folder_sha256(folder: Path) -> str:
    digest = hashlib.sha256()
    for path in sorted(Path(folder).glob("*.json")):
        digest.update(path.name.encode())
        digest.update(hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).digest())
    return digest.hexdigest()


def check_folder(folder: Path, expected_sha256: str) -> None:
    actual = stage_folder_sha256(folder)
    if actual != expected_sha256:
        raise ValueError(f"stage folder {folder} changed: {actual} != {expected_sha256}")


def load_steps(folder: Path, case_id: str) -> list[dict]:
    """The kept S1 steps of one case (steps whose quote failed are in S1.dropped and are not used)."""
    stage = json.loads((Path(folder) / f"{case_id}.json").read_text(encoding="utf-8"))
    if stage["S1"].get("failed"):
        raise ValueError(f"S1 failed for {case_id} in {folder}")
    return stage["S1"]["steps"]


def step_query(step: dict, mode: str) -> str:
    if mode == "quote":
        return step["quote"].strip()
    if mode == "fields":
        return " ".join(part.strip() for part in (step["actor"], step["activity"], step["data_or_object"])
                        if part and part.strip())
    raise ValueError(f"no per-step query mode {mode!r}")


def case_queries(mode: str, description: str, steps: list[dict] | None) -> list[str]:
    """The queries of one case, in step order; an empty query is left out, a repeated query is kept once."""
    if mode not in QUERY_MODES:
        raise ValueError(f"unknown query mode {mode!r}, expected one of {QUERY_MODES}")
    if mode == "description":
        return [description.strip()]
    queries = [step_query(step, mode) for step in steps or []]
    return list(dict.fromkeys(q for q in queries if q))
