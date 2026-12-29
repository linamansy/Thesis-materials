"""The test sets of the dense-RAG comparison (docs/prereg_dense_rag_16nov.md section 3), loaded WITHOUT any model call.

A set (config.yaml dense_rag.test_sets.<name>) has: its descriptions (cases_dir/<id>/description.txt), its key
(targets = accepted_target_ids, else [target_passage_id]; decoy_articles), and its baseline B = the frozen step-router
file (src/freeze_sr.py) with its manifest. The steps for P and E are read from B's stage files, so all arms search
with the same steps.

Checks before anything is used (a failed check raises ValueError):
  - B's frozen file has the SHA-256 written in its manifest;
  - the stage folder is found in this checkout (the manifest may hold an absolute path from another machine: the
    part from "results/" on is used) and holds a stage file for every id;
  - if the set names a step folder hash (config dense_rag.step_folders), the folder still has it;
  - if the set names key / description hashes (FV-D), they still match (SHA-256 after CRLF -> LF; descriptions:
    sorted id + SHA-256 of each description.txt, the recipe of docs/fvd_review_sheet_16nov.md).
"""

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path

from src.config import project_path
from src.retrieval.baseline_steps import check_folder, stage_folder_sha256


def lf_sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def descriptions_sha256(cases_dir: Path, ids) -> str:
    digest = hashlib.sha256()
    for case_id in sorted(ids):
        digest.update(case_id.encode())
        digest.update(bytes.fromhex(lf_sha256(Path(cases_dir) / case_id / "description.txt")))
    return digest.hexdigest()


def local_stage_folder(stages_dir: str) -> Path:
    """The stage folder in this checkout: "C:\\...\\Thesis\\results\\sr_freeze\\X" -> <project>/results/sr_freeze/X."""
    normalised = stages_dir.replace("\\", "/")
    if "/results/" in normalised:
        return project_path("results/" + normalised.split("/results/", 1)[1])
    return project_path(normalised)


def targets_of(item: dict) -> list[str]:
    return list(item.get("accepted_target_ids") or ([item["target_passage_id"]] if item.get("target_passage_id")
                                                    else []))


@dataclass
class TestSet:
    __test__ = False   # a data class, not a pytest test class
    name: str
    role: str
    ids: list[str]
    cases_dir: Path
    key: dict
    baseline_path: Path
    baseline_manifest: dict
    baseline_cases: dict
    stage_folder: Path
    stage_folder_sha256: str
    key_sha256: str
    descriptions_sha256: str
    targets: dict = field(default_factory=dict)    # {id: accepted target ids} (items with a target)
    decoys: dict = field(default_factory=dict)     # {id: decoy articles} (look-alikes)

    def description(self, case_id: str) -> str:
        return (self.cases_dir / case_id / "description.txt").read_text(encoding="utf-8")

    def stage(self, case_id: str) -> dict:
        return json.loads((self.stage_folder / f"{case_id}.json").read_text(encoding="utf-8"))


def load_frozen(path: Path) -> tuple[dict, dict]:
    """(cases, manifest) of a frozen file whose SHA-256 equals its manifest's."""
    path = Path(path)
    manifest = json.loads(path.with_name(f"{path.stem}_manifest.json").read_text(encoding="utf-8"))
    actual = hashlib.sha256(path.read_bytes()).hexdigest()
    if actual != manifest["sha256"]:
        raise ValueError(f"{path} differs from its manifest: {actual} != {manifest['sha256']}")
    return json.loads(path.read_text(encoding="utf-8"))["cases"], manifest


def load_set(config: dict, name: str) -> TestSet:
    section = config["dense_rag"]
    spec = section["test_sets"][name]
    key_path = project_path(spec["key"])
    key = json.loads(key_path.read_text(encoding="utf-8"))
    ids = list(spec.get("ids") or key)
    cases_dir = project_path(spec["cases_dir"])
    key_sha, desc_sha = lf_sha256(key_path), descriptions_sha256(cases_dir, ids)
    if spec.get("key_sha256") and key_sha != spec["key_sha256"]:
        raise ValueError(f"key {key_path} changed: {key_sha} != {spec['key_sha256']}")
    if spec.get("descriptions_sha256") and desc_sha != spec["descriptions_sha256"]:
        raise ValueError(f"descriptions of {name} changed: {desc_sha} != {spec['descriptions_sha256']}")
    baseline_path = project_path(spec["baseline_frozen"])
    if not baseline_path.exists():
        raise ValueError(f"baseline B of {name} not frozen yet: {baseline_path}")
    cases, manifest = load_frozen(baseline_path)
    missing = [i for i in ids if i not in cases]
    if missing:
        raise ValueError(f"baseline {baseline_path} has no cases {missing}")
    folder = local_stage_folder(manifest["stages_dir"])
    no_stage = [i for i in ids if not (folder / f"{i}.json").exists()]
    if no_stage:
        raise ValueError(f"no stage file in {folder} for {no_stage}")
    if spec.get("step_folder"):
        expected = section["step_folders"][spec["step_folder"]]
        if project_path(expected["folder"]) != folder:
            raise ValueError(f"stage folder {folder} is not the one in dense_rag.step_folders: {expected['folder']}")
        check_folder(folder, expected["sha256"])
    targets = {i: targets_of(key[i]) for i in ids if targets_of(key[i])}
    decoys = {i: list(key[i]["decoy_articles"]) for i in ids if key[i].get("decoy_articles")}
    return TestSet(name, spec["role"], ids, cases_dir, key, baseline_path, manifest, cases, folder,
                   stage_folder_sha256(folder), key_sha, desc_sha, targets, decoys)
