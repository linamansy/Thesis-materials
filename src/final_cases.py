"""The final dataset (FIX_LOG Milestone 52): 13 plain PMo bases (generic controls) and 14 variants, each with one added
sentence that makes one law's main rule apply. Folder config.yaml final_run.cases_dir (data/final_cases/<id>/:
description.txt, reference.bpmn, variant.json for variants) with key.json (frozen SHA-256 final_run.key_sha256).
data/cases/ (Study 1 and 2) is not used or changed.
"""

import hashlib
import json
from pathlib import Path

from src.config import project_path


def lf_file_sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def load_key(config: dict) -> dict:
    """key.json, checked against its frozen SHA-256 and every description against the key. Raises ValueError."""
    spec = config["final_run"]
    path = project_path(spec["cases_dir"]) / "key.json"
    if lf_file_sha256(path) != spec["key_sha256"]:
        raise ValueError(f"{path} differs from its frozen SHA-256 {spec['key_sha256']}")
    key = json.loads(path.read_text(encoding="utf-8"))
    for cid, item in key["items"].items():
        if lf_file_sha256(description_path(config, cid)) != item["description_sha256"]:
            raise ValueError(f"the description of {cid} differs from key.json")
    # final_run.excluded_case_ids (FIX_LOG M71, extra study only): cases left out of the runs and the evaluation,
    # e.g. variants that failed the data audit. key.json itself is not changed; the final study excludes nothing.
    excluded = [str(c) for c in spec.get("excluded_case_ids", [])]
    unknown = [c for c in excluded if c not in key["items"]]
    if unknown:
        raise ValueError(f"excluded_case_ids not in key.json: {unknown}")
    if excluded:
        key = dict(key, case_ids=[c for c in key["case_ids"] if c not in excluded],
                   items={c: i for c, i in key["items"].items() if c not in excluded}, excluded_case_ids=excluded)
    # final_run.only_case_ids (FIX_LOG M101, GRIPL Part B only): the run and evaluation use just these cases of the key,
    # in this order. key.json is not changed; the other studies have no such key.
    only = [str(c) for c in spec.get("only_case_ids", [])]
    unknown = [c for c in only if c not in key["items"]]
    if unknown:
        raise ValueError(f"only_case_ids not in key.json: {unknown}")
    if only:
        key = dict(key, case_ids=only, items={c: key["items"][c] for c in only}, only_case_ids=only)
    # A case without a "base" (GRIPL-v2: every model stands alone; GRIPL Part B evaluation) is its own base, so its own
    # reference.bpmn is the base reference. Keys that name a base are unchanged.
    key = dict(key, items={c: ({"base": c} | i) for c, i in key["items"].items()})
    return key


def case_ids(config: dict) -> list[str]:
    return load_key(config)["case_ids"]


def description_path(config: dict, case_id: str) -> Path:
    return project_path(config["final_run"]["cases_dir"]) / case_id / config["paths"]["case_description_file"]
