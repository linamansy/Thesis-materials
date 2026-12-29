"""Part B cases folder (docs/ANALYSIS_PLAN_STUDY2_PART_B.md section 2 and 8.3; added 8 Nov 2026, no LLM call).

What it does, in simple terms: Part B runs on 30 fixed items, FB01-FB14 (data/fresh_validation_b) and FC01-FC16
(data/fresh_validation_c). The runner reads descriptions from ONE folder (--cases-dir), so this module copies the 30
description files, byte for byte, into study2_part_b.cases.cases_dir (data/fresh_validation_part_b/cases/<id>/
description.txt). Only description.txt is copied: the key files (targets, decoys) never go into the cases folder,
because the generator and the mediation agents must never see them. The keys are read here only for their item ids.

  build   copies the 30 files (refuses if the cases folder already exists: never overwritten), checks every copy is
          byte-identical to its source, compares each source with the version committed in git (HEAD, after CRLF->LF:
          the only per-item hashes the repo records), and writes the manifest (study2_part_b.cases.manifest): for every
          item the source path, the copy path, and the SHA-256 of both (raw bytes and after CRLF->LF).
  check   (check_cases, used by src/run_study2.py for a Part B run) refuses unless the manifest's SHA-256 (after
          CRLF->LF) equals the pinned study2_part_b.cases.manifest_sha256, the folder holds exactly the manifest's items
          and every copy's SHA-256 (after CRLF->LF) equals the manifest. CRLF->LF, because a Windows checkout and the
          git copy of the same text file differ only in line endings.

Run from the project root (no LLM, no Ollama):
    .venv\\Scripts\\python.exe -m src.part_b_cases --build     (once)
    .venv\\Scripts\\python.exe -m src.part_b_cases --check
"""

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

from src.config import PROJECT_ROOT, load_config, project_path


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def lf(data: bytes) -> bytes:
    """The bytes after CRLF -> LF."""
    return data.replace(b"\r\n", b"\n")


def lf_sha256(path: Path) -> str:
    """SHA-256 of a file after CRLF -> LF (a Windows checkout and the git copy give the same hash)."""
    return sha256_bytes(lf(Path(path).read_bytes()))


def item_ids(config: dict) -> list[str]:
    """The Part B item ids, in key-file order (FB01..FB14, then FC01..FC16). Only the ids are read from the keys."""
    ids = []
    for key_file in config["study2_part_b"]["oracle_completion"]["key_files"]:
        ids += list(json.loads(project_path(key_file).read_text(encoding="utf-8")))
    return ids


def source_paths(config: dict) -> dict[str, Path]:
    """Item id -> its source description file, from the source folders (study2_part_b.cases.source_dirs)."""
    cases = config["study2_part_b"]["cases"]
    name = config["paths"]["case_description_file"]
    found = {}
    for source_dir in cases["source_dirs"]:
        for folder in sorted(p for p in project_path(source_dir).iterdir() if p.is_dir()):
            if folder.name in found:
                raise ValueError(f"item {folder.name} is in more than one source folder")
            found[folder.name] = folder / name
    expected = item_ids(config)
    if sorted(found) != sorted(expected) or len(expected) != cases["n_items"]:
        raise ValueError(f"source folders hold {sorted(found)}, the keys name {sorted(expected)} "
                         f"(expected {cases['n_items']} items)")
    missing = [str(p) for p in found.values() if not p.is_file()]
    if missing:
        raise ValueError(f"missing description files: {missing}")
    return {i: found[i] for i in expected}


def relative(path: Path) -> str:
    """A path as the repo writes it (relative to the project root, forward slashes; a path outside it as it is)."""
    resolved = Path(path).resolve()
    if PROJECT_ROOT.resolve() in resolved.parents:
        return resolved.relative_to(PROJECT_ROOT.resolve()).as_posix()
    return resolved.as_posix()


def git_committed(path: Path, run=subprocess.run) -> bytes | None:
    """The file's content as committed in HEAD (None if git fails or the file is not committed)."""
    try:
        return run(["git", "show", f"HEAD:{relative(path)}"], cwd=PROJECT_ROOT, capture_output=True, check=True,
                   timeout=60).stdout
    except (OSError, subprocess.SubprocessError):
        return None


def build(config: dict, run=subprocess.run) -> dict:
    """Copy the 30 descriptions, verify the copies and write the manifest; returns the manifest."""
    cases = config["study2_part_b"]["cases"]
    target_dir, manifest_path = project_path(cases["cases_dir"]), project_path(cases["manifest"])
    if target_dir.exists() or manifest_path.exists():
        raise FileExistsError(f"{target_dir} or {manifest_path} already exists; never overwritten")
    sources = source_paths(config)
    name = config["paths"]["case_description_file"]
    items, git_differs = {}, []
    for item, source in sources.items():
        committed = git_committed(source, run)
        if committed is None or lf(committed) != lf(source.read_bytes()):
            git_differs.append(item)
        target = target_dir / item / name
        target.parent.mkdir(parents=True)
        shutil.copyfile(source, target)
        if target.read_bytes() != source.read_bytes():
            raise RuntimeError(f"copy of {item} differs from its source {source}")
        items[item] = {"source": relative(source), "source_sha256": sha256_bytes(source.read_bytes()),
                       "source_sha256_lf": lf_sha256(source), "file": relative(target),
                       "sha256": sha256_bytes(target.read_bytes()), "sha256_lf": lf_sha256(target)}
    if git_differs:
        shutil.rmtree(target_dir)
        raise ValueError(f"sources differ from the committed version (HEAD): {git_differs}; nothing written")
    manifest = {"description": "Part B cases folder: byte-copies of the 30 item descriptions (src/part_b_cases.py). "
                               "Checks use sha256_lf (after CRLF->LF).",
                "cases_dir": cases["cases_dir"], "description_file": name, "n_items": len(items),
                "sources_equal_git_head": True, "items": items}
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


def check_cases(config: dict) -> dict:
    """Refuse (ValueError) unless the manifest has the pinned hash and every copy matches it; returns the manifest."""
    cases = config["study2_part_b"]["cases"]
    manifest_path, pinned = project_path(cases["manifest"]), cases.get("manifest_sha256") or ""
    if not pinned:
        raise ValueError("study2_part_b.cases.manifest_sha256 is empty; pin the manifest hash first")
    if not manifest_path.is_file():
        raise ValueError(f"no Part B cases manifest {manifest_path}")
    if lf_sha256(manifest_path) != pinned:
        raise ValueError(f"{manifest_path} differs from study2_part_b.cases.manifest_sha256 "
                         f"({lf_sha256(manifest_path)} != {pinned})")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    target_dir = project_path(cases["cases_dir"])
    present = sorted(p.name for p in target_dir.iterdir()) if target_dir.is_dir() else []
    if present != sorted(manifest["items"]):
        raise ValueError(f"{target_dir} holds {present}, the manifest lists {sorted(manifest['items'])}")
    differ = []
    for item, entry in manifest["items"].items():
        folder = target_dir / item
        files = sorted(p.name for p in folder.iterdir())
        path = folder / manifest["description_file"]
        if files != [manifest["description_file"]] or lf_sha256(path) != entry["sha256_lf"]:
            differ.append(item)
    if differ:
        raise ValueError(f"Part B case files differ from the manifest: {differ}")
    return manifest


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Part B cases folder: build once, or check against the manifest.")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--build", action="store_true", help="copy the 30 descriptions and write the manifest")
    group.add_argument("--check", action="store_true", help="check the folder against the pinned manifest")
    args = parser.parse_args(argv)
    config = load_config()
    try:
        if args.build:
            manifest = build(config)
            path = project_path(config["study2_part_b"]["cases"]["manifest"])
            print(f"Built {manifest['n_items']} items; every copy == source; sources == git HEAD (after CRLF->LF).")
            print(f"Manifest {path}  sha256 (after CRLF->LF) {lf_sha256(path)}")
        else:
            manifest = check_cases(config)
            print(f"PASS: {manifest['n_items']} Part B case files match the pinned manifest.")
    except (FileExistsError, ValueError, RuntimeError) as e:
        sys.exit(f"Refused: {e}")


if __name__ == "__main__":
    main()
