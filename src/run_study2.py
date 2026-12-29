"""Study 2 runner: C1, C2 and C3 for ONE case or variant id, reading the frozen SR retrieval (src/freeze_sr.py).

The three conditions differ only in the knowledge block, as in Study 1:
  C1  "No domain knowledge provided."
  C2  the case's frozen passages (study2_run.frozen_retrieval), verbatim, in rank order
  C3  the same frozen passages, mediated by C3 v2 (OrchestratorV2, current defaults); the ApplicabilityAgentV2 calls
      named in study2_run.think_calls (CheckIfCallV2, SecondLookCallV2, VerifierCallV2) are sent with think: true.
      Only with --c3-version v3 (Part B, docs/C3_V3_RULES.md): C3 v3 (OrchestratorV3 + ApplicabilityAgentV3, the same
      think_calls) instead; the default is v2 (study2_run.c3_version) and then nothing differs from before.
All three read the same description file (data/cases/<id>/description.txt). Retrieval is never run here.

C3b (OPTIONAL_CONDITIONS; a separate, labelled sensitivity analysis, NOT one of the conditions C1/C2/C3; run only if
--conditions names it): C3's block + the Indeterminate rules of the SAME run's C3 mediation file
(src/mediation/c3b_block.py, config.yaml study2_run.c3b). Only the generator is called (no agent). Refused unless the
run already has C3/mediation/<id>.json and C3/<id>/validation.json, and the mediation file's block equals the block C3's
generator read (C3/<id>/knowledge_block.txt); the mediation file's SHA-256 is checked again when the block is built.
results/runs/<run_id>/C3b/<id>/c3b_source.json records the sources (mediation file, C3 block and template SHA-256,
cap, ordering, included and excluded rule ids).

Generator: Study 1's harness (bpmngen_harness/run_bpmngen.ts, generator.type bpmngen) through ExperimentRunner. Only
the config view differs (src/study2_config.py, with the Study 2 corpus and the frozen SR file).
Retry rule (decided by Lina, 2 Nov 2026; the same for C1, C2 and C3): up to study2_run.max_generator_attempts generator
calls per case, each in its own folder <case>/attempts/<n>/ (nothing overwritten), all with the SAME knowledge block
(C3 mediation runs once). The first attempt whose file is valid after Study 1's rescue (src/di_rescue.py with
src/validator.py, as the evaluator's scored_model) stops the loop. Timeouts, cut-offs and harness errors are failed
attempts. The chosen attempt (the first valid one, else the last) is copied to the case folder, where the evaluator
reads it; <case>/attempts.json lists every attempt. attempts/1/ is the first attempt on its own. Every attempt must send
a byte-identical Ollama request (SHA-256), or the run stops. An Ollama or setup error stops the run as before.

Refused before anything runs: a held-out variant id (mediation_test.held_out_variants), a Study 1 run id
(statistics.runs), a generator other than bpmngen, an Ollama version other than study2_gdpr.ollama_version, a frozen file whose SHA-256 differs from its manifest or that does
not hold the case or holds 0 passages for it, and any condition whose case folder (or, for C3, mediation file) already exists in the run: an
existing run is never overwritten or resumed (use a new --run-id). Once study2_run.reference_run_id is set, every other
run id must have the reference run's settings (SAME_AS_REFERENCE, from its run_info.json) or it does not start.

Outputs, as Study 1: results/runs/<run_id>/run_info.json, results/runs/<run_id>/<condition>/<id>/...,
results/runs/<run_id>/C3/mediation/<id>.json, results/logs/<condition>_<run_id>.jsonl.

Run from the project root (Ollama running):
    .venv\\Scripts\\python.exe -m src.run_study2 --case 01.1 --run-id study2_01.1_rep1
    (optional: --conditions C2,C3; --repetition 2; --fresh: unload the model from Ollama before each condition
     and, in C3, again after the mediation, before generator attempt 1;
     --frozen PATH: another frozen file, manifest = PATH with _manifest.json; a file in the folder of
     study2_run.smoke_frozen_retrieval only for run ids starting with evaluation.smoke_run_prefix)

Repetition guard (added 6 Nov 2026): a Study 2 pass id study2_rep<n> must be run with --repetition n, or the run stops
before anything is read or written. Other run ids (smoke_..., dev ids) are not checked.

Added 8 Nov 2026 (Part B): --c3-version v2|v3 (default study2_run.c3_version = v2). v3 needs C3 among the
conditions and the stored v3 hashes (src/c3_version_v3.changed_v3_items == []); the v2 hash check runs as always.
run_info.json records "c3_version" (v2 or v3); a v3 run also records "c3_v3_hashes". The reference check compares every
SAME_AS_REFERENCE setting except "c3_version" for a v3 run (v3 = v2 + one rule, so c3_v2_hashes must still match).

Added 14 Nov 2026 (development only, like F5): --verifier-promotion (default study2_run.verifier_promotion = false).
C3 v2 with the flags subclass (src/agents/applicability_agent_flags.py, step h2; no frozen v2 file changed): an IF item still
not_stated whose closest_sentence is verbatim in the description goes once to the existing verifier; "yes" -> confirmed
("verifier promotion"), never contradicted. Needs C3 and C3 v2; refused for study2_rep<n> / study2b_rep<n>. Only when
on, run_info.json records "verifier_promotion": true. Off: nothing differs from before.

Added 15 Nov 2026 (development only, like F5): --quote-ellipsis-tolerant (default study2_run.quote_ellipsis_tolerant =
false). Fix 2 in the same flags subclass: a description quote with an ellipsis is checked fragment by fragment by the
law-quote rule of fix B (each fragment >= 4 words, found, in order). Same checks and recording as --verifier-promotion;
both flags may be on together (one flags agent).

Added 13 Nov 2026 (build fix F5, development only): --requirement-retry (default study2_run.requirement_retry = false).
C3 v2 with RequirementAgentF5 (src/agents/requirement_agent_f5.py: one retry, picking triggers and duty from phrases code
copied from the passage, of an Applicable rule whose requirement failed the code checks) and OrchestratorF5. Needs C3
among the conditions and C3 v2; refused for the pass ids study2_rep<n> and study2b_rep<n>. Only when on, run_info.json
records "requirement_retry": true. Off: nothing differs from before (same classes, same files, same run_info.json).

Part B run id (added 8 Nov 2026, docs/ANALYSIS_PLAN_STUDY2_PART_B.md): study2b_rep<n> (only study2b_rep1). check_part_b
refuses anything but conditions C1/C2/C3, C3 v2, --fresh, a --frozen file whose SHA-256 (after CRLF->LF) equals
study2_part_b.run.frozen_sha256 (empty = refused), and --cases-dir = the Part B cases folder (checked against its pinned
manifest, src/part_b_cases.py). Its settings are compared with study2_part_b.run.reference_run_id (study2_rep1) on
SAME_AS_REFERENCE except frozen_sha256, plus PART_B_ALSO_SAME. Every other run id is checked exactly as before.

Added 4 Nov 2026 for the fresh validation set (items without a reference BPMN); both default off, C1/C2/C3 unchanged:
  --cases-dir DIR   read the description from DIR/<id>/description.txt instead of paths.cases (data/cases); stored in
                    run_info.json as "cases_dir"
  --mediation-only  only with --conditions C3: the C3 mediation exactly as in a full run (same checks, frozen-file
                    SHA-256, Ollama version guard, think_calls, --fresh, run_info.json), but no generator: the
                    generator setup check and BPMNGen are skipped, and only C3/mediation/<id>.json is written (no
                    C3/<id>/ folder, no validation.json). Stored in run_info.json as "mediation_only": true.
"""

import argparse
import copy
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from run_experiment import (MEDIATION_ROLES, RunInterrupted, bpmngen_file_settings, bpmngen_library_settings,
                            create_llm, ollama_settings, print_summary)
from src.bpmngen_generator import GeneratorSetupError
from src.agents.applicability_agent_flags import ApplicabilityAgentFlags
from src.agents.applicability_agent_v2 import ApplicabilityAgentV2
from src.agents.applicability_agent_v3 import ApplicabilityAgentV3
from src.agents.relevance_agent_v2 import RelevanceAgentV2
from src.agents.requirement_agent_f5 import RequirementAgentF5
from src.agents.requirement_agent_v2 import RequirementAgentV2
from src.c3_version import c3_v2_fingerprint, changed_v2_items
from src.c3_version_v3 import c3_v3_fingerprint, changed_v3_items
from src.config import PROJECT_ROOT, load_config, project_path
from src.di_rescue import DIRescue
from src.freeze_sr import frozen_paths, held_out_ids, with_cases_dir
from src.llm.base_llm import LLMUnavailableError
from src.logger import RunLogger
from src.mediation.c3b_block import C3bBlockBuilder, sha256_of
from src.orchestrator_f5 import OrchestratorF5
from src.orchestrator_v3 import OrchestratorV3
from src.part_b_cases import check_cases as check_part_b_cases
from src.prompt_texts import load_c3_block_template
from src.run_folder import RunFolder, now
from src.run_variant_01_1 import VariantRunner
from src.study2_config import study2_view

CONDITIONS = ["C1", "C2", "C3"]
OPTIONAL_CONDITIONS = ["C3b"]     # sensitivity analysis only; never in the default --conditions
C3B = "C3b"
C3B_SOURCE_FILE = "c3b_source.json"   # <run>/C3b/<case>/c3b_source.json
# settings every Study 2 run must share with the reference run (study2_run.reference_run_id)
SAME_AS_REFERENCE = ["ollama_version", "model_digest", "generator_digest", "ollama_server_env", "bpmngen_file_hashes",
                     "bpmngen_library_versions", "think_calls", "frozen_sha256", "c3_version", "c3_v2_hashes", "fresh"]
ATTEMPTS_DIR = "attempts"          # <case>/attempts/<n>/: every generator attempt of the case
GIT_DIRTY_FILES_MAX = 20         # run_info git_dirty_files: at most this many tracked files that differ from HEAD
ATTEMPTS_FILE = "attempts.json"    # <case>/attempts.json: the attempts, the chosen one and why the loop stopped
PASS_RUN_ID = re.compile(r"^study2_rep(\d+)$")   # Study 2 pass ids: study2_rep1..3, --repetition must be the number
PART_B_RUN_ID = re.compile(r"^study2b_rep(\d+)$")   # Part B pass ids (only study2b_rep1: study2_part_b.run.repetitions)
# Part B (check_part_b_reference): SAME_AS_REFERENCE except frozen_sha256 (Part B has its own frozen file, pinned in
# study2_part_b.run.frozen_sha256), plus the generator and model settings run_info.json also records
PART_B_ALSO_SAME = ["provider", "model", "temperature", "generator", "seed", "num_ctx", "think", "max_tokens",
                    "generator_think_param", "max_generator_attempts"]
UNLOAD_BEFORE_CONDITION = "before_condition"                    # --fresh unload events in run_info.json (part "unloads")
UNLOAD_AFTER_MEDIATION = "after_mediation_before_generator"
C3_VERSIONS = ["v2", "v3"]          # --c3-version; the default is study2_run.c3_version (v2)
C3_V3 = "v3"


# ---------- checks and config view ----------

def check_case(config: dict, case_id: str) -> None:
    if case_id in held_out_ids(config):
        raise ValueError(f"{case_id} is a held-out variant; it is never run")
    if not (project_path(config["paths"]["cases"]) / case_id / config["paths"]["case_description_file"]).exists():
        raise ValueError(f"no case description for {case_id}")


def check_repetition(run_id: str, repetition: int) -> None:
    """A Study 2 pass id (study2_rep<n>, Part B study2b_rep<n>) must be run with --repetition n. Other run ids are not
    checked. (Part B allows only study2b_rep1: check_part_b.)"""
    match = PASS_RUN_ID.match(run_id) or PART_B_RUN_ID.match(run_id)
    if match and int(match.group(1)) != repetition:
        raise ValueError(f"run id {run_id!r} is pass {int(match.group(1))}, but --repetition is {repetition}; "
                         f"they must be equal")


def check_run_id(config: dict, run_id: str) -> None:
    if not run_id or run_id in config["statistics"]["runs"]:
        raise ValueError(f"run id {run_id!r} is empty or a Study 1 run")


def check_smoke_frozen(config: dict, frozen: str | None, run_id: str) -> None:
    """A frozen file in the smoke folder (study2_run.smoke_frozen_retrieval) is only for smoke run ids."""
    smoke_dir = project_path(config["study2_run"]["smoke_frozen_retrieval"]).resolve().parent
    path = frozen_paths(config, frozen)[0].resolve()
    if smoke_dir in path.parents and not run_id.startswith(config["evaluation"]["smoke_run_prefix"]):
        raise ValueError(f"{path} is a smoke frozen file; run id {run_id!r} must start with "
                         f"{config['evaluation']['smoke_run_prefix']!r}")


def load_frozen(config: dict, case_id: str, frozen: str | None = None) -> str:
    """Check the frozen SR file against its manifest and that it holds the case; returns its SHA-256."""
    path, manifest_path = frozen_paths(config, frozen)
    sha = hashlib.sha256(path.read_bytes()).hexdigest()
    expected = json.loads(manifest_path.read_text(encoding="utf-8"))["sha256"]
    if sha != expected:
        raise RuntimeError(f"{path} differs from its manifest (frozen file changed): {sha} != {expected}")
    cases = json.loads(path.read_text(encoding="utf-8"))["cases"]
    if case_id not in cases:
        raise ValueError(f"case {case_id} is not in the frozen file {path}")
    if not cases[case_id]["passages"]:
        raise ValueError(f"case {case_id} has 0 passages in the frozen file {path}; it is never run")
    return sha


def git_state(run=subprocess.run) -> dict:
    """Record only (never checked, not in SAME_AS_REFERENCE): the commit the run starts from and whether any TRACKED
    file differs from it (staged or not; untracked files are ignored). If git is missing or fails: null for all three,
    and the run goes on. run replaces subprocess.run (tests)."""
    def git(*args: str) -> str:
        return run(["git", "-c", "core.quotepath=off", *args], cwd=PROJECT_ROOT, capture_output=True, text=True,
                   encoding="utf-8", check=True, timeout=60).stdout
    try:
        commit = git("rev-parse", "HEAD").strip()
        changed = [line.strip() for line in git("diff", "--name-only", "HEAD").splitlines() if line.strip()]
    except (OSError, subprocess.SubprocessError):
        return {"git_commit": None, "git_dirty": None, "git_dirty_files": None}
    return {"git_commit": commit, "git_dirty": bool(changed), "git_dirty_files": changed[:GIT_DIRTY_FILES_MAX]}


def check_c3_v2_frozen(config: dict) -> None:
    """Study 2 preflight: stop unless every C3 v2 part (prompts, schemas, block template, checker code) has the hashes
    in study2_run.c3_hashes_file (src/c3_version.py). Needs no Ollama; runs for every condition."""
    changed = changed_v2_items(config)
    if changed:
        raise ValueError(f"C3 {config['study2_run']['c3_version']} differs from {config['study2_run']['c3_hashes_file']}"
                         f" (changed: {', '.join(changed)}); make a new C3 version instead of editing this one")


def lf_sha256(path: Path) -> str:
    """SHA-256 of a file after CRLF -> LF, so a Windows checkout and the git copy give the same hash."""
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def check_main_frozen(config: dict, frozen: str | None) -> None:
    """Study 2 preflight: if the run uses the main frozen SR file (study2_run.frozen_retrieval), stop unless its
    LF-normalised SHA-256 equals study2_run.frozen_sha256. Another --frozen file (dev, fresh, smoke) is not checked."""
    main_path = project_path(config["study2_run"]["frozen_retrieval"]).resolve()
    if frozen_paths(config, frozen)[0].resolve() != main_path:
        return
    sha, expected = lf_sha256(main_path), config["study2_run"]["frozen_sha256"]
    if sha != expected:
        raise ValueError(f"the main frozen file {main_path} differs from study2_run.frozen_sha256 "
                         f"({sha} != {expected}); it was changed or replaced since it was frozen")


def check_c3_version(config: dict, c3_version: str, conditions: list[str]) -> None:
    """--c3-version: v2 or v3. v3 only with C3 among the conditions and with the stored v3 hashes unchanged."""
    if c3_version not in C3_VERSIONS:
        raise ValueError(f"--c3-version must be one of {C3_VERSIONS}, not {c3_version!r}")
    if c3_version != C3_V3:
        return
    if "C3" not in conditions:
        raise ValueError(f"--c3-version v3 needs C3 among the conditions, not {conditions}")
    changed = changed_v3_items(config)
    if changed:
        raise ValueError(f"C3 v3 differs from {config['c3_v3']['c3_hashes_file']} (changed: {', '.join(changed)})")


def check_dev_only_flag(flag: str, run_id: str, conditions: list[str], c3_version: str, on: bool) -> None:
    """A development-only C3 v2 flag (--requirement-retry, --verifier-promotion): needs C3 among the conditions and
    C3 v2; refused for the pass ids study2_rep<n> and study2b_rep<n>. Off: nothing is checked."""
    if not on:
        return
    if PASS_RUN_ID.match(run_id) or PART_B_RUN_ID.match(run_id):
        raise ValueError(f"{flag} is refused for the pass id {run_id!r} (development runs only)")
    if "C3" not in conditions:
        raise ValueError(f"{flag} needs C3 among the conditions, not {conditions}")
    if c3_version != "v2":
        raise ValueError(f"{flag} is only for C3 v2, not {c3_version!r}")


def check_requirement_retry(run_id: str, conditions: list[str], c3_version: str, requirement_retry: bool) -> None:
    """--requirement-retry (F5, development only): see check_dev_only_flag."""
    check_dev_only_flag("--requirement-retry", run_id, conditions, c3_version, requirement_retry)


def check_part_b(config: dict, run_id: str, case_id: str, conditions: list[str], c3_version: str, fresh: bool,
                 frozen: str | None, cases_dir: str | None) -> None:
    """Part B run ids (study2b_rep<n>) only; any other run id returns at once (Part A unchanged). Refuses unless:
    n is in study2_part_b.run.repetitions (one pass), the conditions are from study2_part_b.run.conditions (no C3b),
    the C3 version is study2_part_b.run.c3_version (v2), --fresh is on, study2_part_b.run.frozen_sha256 is set and
    equals the --frozen file's SHA-256 (after CRLF->LF), and --cases-dir is the Part B cases folder, which matches its
    pinned manifest (src/part_b_cases.check_cases) and holds the item."""
    match = PART_B_RUN_ID.match(run_id)
    if not match:
        return
    run = config["study2_part_b"]["run"]
    if int(match.group(1)) not in run["repetitions"]:
        raise ValueError(f"Part B allows only the passes {run['repetitions']}, not {run_id!r}")
    if not conditions or any(c not in run["conditions"] for c in conditions):
        raise ValueError(f"Part B conditions must be from {run['conditions']} (no C3b), not {conditions}")
    if c3_version != run["c3_version"]:
        raise ValueError(f"Part B uses C3 {run['c3_version']}, not {c3_version!r}")
    if not fresh:
        raise ValueError("Part B needs --fresh")
    pinned = run.get("frozen_sha256") or ""
    if not pinned:
        raise ValueError("study2_part_b.run.frozen_sha256 is empty; set it after the Part B retrieval freeze")
    if frozen is None:
        raise ValueError("Part B needs --frozen (the Part B frozen file), not the Part A default")
    sha = lf_sha256(frozen_paths(config, frozen)[0])
    if sha != pinned:
        raise ValueError(f"the --frozen file differs from study2_part_b.run.frozen_sha256 ({sha} != {pinned})")
    expected_dir = config["study2_part_b"]["cases"]["cases_dir"]
    if cases_dir is None or project_path(cases_dir).resolve() != project_path(expected_dir).resolve():
        raise ValueError(f"Part B needs --cases-dir {expected_dir}, not {cases_dir!r}")
    if case_id not in check_part_b_cases(config)["items"]:
        raise ValueError(f"{case_id} is not a Part B item")


def check_part_b_reference(config: dict, settings: dict) -> None:
    """Part B: stop unless every setting in SAME_AS_REFERENCE except frozen_sha256 (checked by check_part_b against
    its own pin), and every PART_B_ALSO_SAME setting, equals study2_part_b.run.reference_run_id's run_info.json.
    The reference must exist."""
    reference = config["study2_part_b"]["run"].get("reference_run_id") or ""
    path = project_path(config["paths"]["runs"]) / reference / config["paths"]["run_info_file"]
    if not reference or not path.exists():
        raise ValueError(f"Part B reference run {reference!r} has no {path}")
    ref = json.loads(path.read_text(encoding="utf-8"))
    keys = [k for k in SAME_AS_REFERENCE if k != "frozen_sha256"] + PART_B_ALSO_SAME
    different = {k: (ref.get(k), settings.get(k)) for k in keys if ref.get(k) != settings.get(k)}
    if different:
        raise ValueError(f"settings differ from the Part B reference run {reference} (theirs vs now): {different}")


def check_same_as_reference(config: dict, settings: dict, run_id: str) -> None:
    """Stop unless every setting in SAME_AS_REFERENCE equals the reference run's run_info.json. No check while
    study2_run.reference_run_id is empty, or for the reference run itself (its own folder keeps its settings).
    A C3 v3 run (settings c3_version "v3") is compared on every setting except c3_version.
    A Part B run id (study2b_rep<n>) is compared by check_part_b_reference instead."""
    if PART_B_RUN_ID.match(run_id):
        check_part_b_reference(config, settings)
        return
    reference = config["study2_run"].get("reference_run_id") or ""
    if not reference or run_id == reference:
        return
    path = project_path(config["paths"]["runs"]) / reference / config["paths"]["run_info_file"]
    if not path.exists():
        raise ValueError(f"reference run {reference!r} has no {path}")
    ref = json.loads(path.read_text(encoding="utf-8"))
    keys = [k for k in SAME_AS_REFERENCE if not (k == "c3_version" and settings.get("c3_version") == C3_V3)]
    different = {k: (ref.get(k), settings.get(k)) for k in keys if ref.get(k) != settings.get(k)}
    if different:
        raise ValueError(f"settings differ from the reference run {reference} (theirs vs now): {different}")


def run_view(config: dict, case_id: str, frozen: str | None = None) -> dict:
    """Study 2 config view for one case: the Study 2 corpus and the frozen SR file (frozen, or the default)."""
    view = copy.deepcopy(study2_view(config))
    view["paths"]["passages"] = config["study2_corpus"]["passages"]
    view["paths"]["frozen_retrieval"] = frozen or config["study2_run"]["frozen_retrieval"]
    view["cases"]["ids"] = [case_id]
    return view


def check_not_existing(view: dict, folder: RunFolder, conditions: list[str], case_id: str) -> None:
    """Refuse if any condition to run already has a folder (or C3 mediation file) for the case."""
    existing = [folder.condition_dir(c) / case_id for c in conditions if (folder.condition_dir(c) / case_id).exists()]
    if "C3" in conditions:
        trail = folder.condition_dir("C3") / view["paths"]["mediation_dir"] / f"{case_id}.json"
        existing += [trail] if trail.exists() else []
    if existing:
        raise FileExistsError(f"already in run {folder.run_id!r}, never overwritten: {[str(p) for p in existing]}. "
                              f"Choose a new --run-id.")


def check_c3b_ready(view: dict, folder: RunFolder, case_id: str) -> dict:
    """C3b needs the SAME run's finished C3: its mediation file and C3/<case>/validation.json, and the mediation file's
    block must be the block C3's generator read. Returns the sources (paths and SHA-256) for c3b_source.json."""
    paths = view["paths"]
    c3_case = folder.condition_dir("C3") / case_id
    mediation = folder.condition_dir("C3") / paths["mediation_dir"] / f"{case_id}.json"
    missing = [str(p) for p in (mediation, c3_case / paths["validation_file"], c3_case / paths["knowledge_block_file"])
               if not p.exists()]
    if missing:
        raise FileNotFoundError(f"C3b needs C3 of the same run {folder.run_id!r} first; missing: {missing}")
    block = json.loads(mediation.read_text(encoding="utf-8"))["knowledge_block"]
    c3_knowledge = c3_case / paths["knowledge_block_file"]
    if c3_knowledge.read_text(encoding="utf-8") != block.strip() + "\n":
        raise GeneratorSetupError(f"{mediation} does not hold the block C3's generator read ({c3_knowledge})")
    template = view["study2_run"]["c3b"]["template"]
    return {"mediation_file": str(mediation), "mediation_sha256": sha256_of(mediation),
            "c3_block_file": str(c3_knowledge), "c3_block_sha256": sha256_of(c3_knowledge),
            "template": template, "template_sha256": sha256_of(project_path(template))}


# ---------- C3 v2 with thinking calls, generator retry rule ----------

def file_sha256(path: Path) -> str | None:
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else None


class RunOrchestratorV3(OrchestratorV3):
    """OrchestratorV3 as the runner calls it (one audit file per case, no run summary), as RunOrchestratorV2."""

    def save_run_summary(self, run_id: str) -> None:
        pass


class RunOrchestratorF5(OrchestratorF5):
    """OrchestratorF5 as the runner calls it (one audit file per case, no run summary), as RunOrchestratorV2."""

    def save_run_summary(self, run_id: str) -> None:
        pass


class Study2Runner(VariantRunner):
    """VariantRunner (C3 = C3 v2) whose named ApplicabilityAgentV2 calls go through think_llm, with the generator
    retry rule (study2_run.max_generator_attempts, see the module text)."""

    def __init__(self, config: dict, condition: str, logger: RunLogger, output_dir: Path,
                 agent_llms: dict | None = None, bpmngen=None, generator_digest: str | None = None,
                 think_llm=None, mediation_only: bool = False, c3_version: str = "v2",
                 requirement_retry: bool = False, verifier_promotion: bool = False,
                 quote_ellipsis_tolerant: bool = False):
        super().__init__(config, condition, logger, output_dir, agent_llms, bpmngen, generator_digest)
        if mediation_only and condition != "C3":
            raise ValueError(f"--mediation-only is only for C3, not {condition}")
        if c3_version not in C3_VERSIONS:
            raise ValueError(f"c3_version must be one of {C3_VERSIONS}, not {c3_version!r}")
        self.mediation_only = mediation_only
        if condition == "C3" and c3_version == C3_V3:   # same arguments as VariantRunner's v2 orchestrator
            self.orchestrator = RunOrchestratorV3(
                RelevanceAgentV2(agent_llms["relevance"], logger),
                ApplicabilityAgentV3(agent_llms["applicability"], logger, config=config),
                RequirementAgentV2(agent_llms["requirement"], logger),
                self.frozen_cases, self.output_dir / config["paths"]["mediation_dir"],
                load_c3_block_template(config, "c3_block_template_v2"), self.no_knowledge_text)
        if condition == "C3" and requirement_retry:   # F5: v2's agents, the requirement agent with the retry
            if c3_version != "v2":
                raise ValueError(f"requirement_retry is only for C3 v2, not {c3_version!r}")
            self.orchestrator = RunOrchestratorF5(
                RelevanceAgentV2(agent_llms["relevance"], logger),
                ApplicabilityAgentV2(agent_llms["applicability"], logger, config=config),
                RequirementAgentF5(agent_llms["requirement"], logger),
                self.frozen_cases, self.output_dir / config["paths"]["mediation_dir"],
                load_c3_block_template(config, "c3_block_template_v2"), self.no_knowledge_text)
        if condition == "C3" and (verifier_promotion or quote_ellipsis_tolerant):   # the flags subclass replaces v2
            if c3_version != "v2":
                raise ValueError(f"verifier_promotion / quote_ellipsis_tolerant are only for C3 v2, not {c3_version!r}")
            self.orchestrator.applicability_agent = ApplicabilityAgentFlags(
                agent_llms["applicability"], logger, config=config, verifier_promotion=verifier_promotion,
                quote_ellipsis_tolerant=quote_ellipsis_tolerant)
        if condition == "C3":
            from scripts.oracle_o2 import give_thinking
            give_thinking(self.orchestrator.applicability_agent, list(config["study2_run"]["think_calls"]),
                          think_llm)
        if condition == C3B:
            self.c3b = C3bBlockBuilder.from_config(config)
            self.c3b_sources = {}   # case id -> check_c3b_ready(...), set by run_condition before the run
        self.max_attempts = config["study2_run"]["max_generator_attempts"]
        self.rescue = DIRescue(self.validator)
        self.request_path = Path(config["paths"]["bpmngen_output_dir"]) / config["paths"]["bpmngen_request_file"]
        self.unload_before_generator = None   # --fresh, C3 only: set by run_condition (unload after the mediation)

    def knowledge_block(self, case_id: str, description: str) -> str:
        """C1, C2 and C3 as ExperimentRunner; C3b from the same run's C3 mediation file (no agent is called)."""
        if self.condition == C3B:
            return self.c3b_block(case_id)
        return super().knowledge_block(case_id, description)

    def c3b_block(self, case_id: str) -> str:
        """The C3b block; writes <case>/c3b_source.json. A changed mediation file stops the run (never a result)."""
        sources = self.c3b_sources[case_id]
        mediation_path = Path(sources["mediation_file"])
        if sha256_of(mediation_path) != sources["mediation_sha256"]:
            raise GeneratorSetupError(f"{mediation_path} changed since the C3b checks (SHA-256)")
        built = self.c3b.build(json.loads(mediation_path.read_text(encoding="utf-8")))
        source = {"condition": C3B, "case_id": case_id, "run_id": self.logger.run_id, **sources,
                  "max_rules": self.c3b.max_rules, "order": self.c3b.order, "c3b_equals_c3": built["c3b_equals_c3"],
                  "c3b_block_sha256": hashlib.sha256(built["block"].encode("utf-8")).hexdigest(),
                  "included": built["included"], "excluded": built["excluded"]}
        (self.output_dir / case_id / C3B_SOURCE_FILE).write_text(json.dumps(source, indent=2, ensure_ascii=False),
                                                                 encoding="utf-8")
        return built["block"]

    def run_case(self, case_id: str) -> dict:
        """--mediation-only: the C3 knowledge block only (the orchestrator writes C3/mediation/<id>.json), read from the
        same description file as a full run; no case folder, no generator. Otherwise ExperimentRunner.run_case."""
        if not self.mediation_only:
            return super().run_case(case_id)
        description = (self.cases_dir / case_id / self.description_file).read_text(encoding="utf-8")
        record = {"case_id": case_id, "condition": self.condition, "run_id": self.logger.run_id,
                  "mediation_only": True, "mediation_file": str(self.orchestrator.output_dir / f"{case_id}.json"),
                  "errors": []}
        try:
            self.knowledge_block(case_id, description)
        except (LLMUnavailableError, GeneratorSetupError):
            raise  # no result for this case, as in a full run
        except Exception as e:  # recorded and shown, as a full run records a failed knowledge block
            record["errors"] = [f"mediation failed with {type(e).__name__}: {e}"]
        return record

    def valid_after_rescue(self, record: dict, bpmn_path: Path) -> bool:
        """Valid, or rescued by Study 1's rule: the same test as Evaluator.scored_model, with the same classes."""
        if record["generation_succeeded"] and record["valid"]:
            return True
        if record["generation_succeeded"] and bpmn_path.exists():
            with tempfile.TemporaryDirectory() as work:
                return self.rescue.rescue(bpmn_path, Path(work)) is not None
        return False

    def run_case_bpmngen(self, case_id: str, description_path: Path, description: str, case_dir: Path) -> dict:
        """The knowledge block once (C3: the mediation runs once), then up to max_attempts generator calls."""
        try:
            knowledge = self.knowledge_block(case_id, description)
        except (LLMUnavailableError, GeneratorSetupError):
            raise  # no result for this case; validation.json is NOT written
        except Exception as e:  # a failed generation, as in Study 1; the mediation is never repeated
            first_dir = case_dir / ATTEMPTS_DIR / "1"
            first_dir.mkdir(parents=True)
            record = self.write_failed_generation(case_id, first_dir, e)
            return self.finish_case(case_dir, first_dir, record, [], "knowledge_block_failed")
        if self.unload_before_generator:   # --fresh, C3: attempt 1 starts on a freshly loaded model, as in C1 and C2
            self.unload_before_generator()
        attempts, first_sha = [], None
        for n in range(1, self.max_attempts + 1):
            attempt_dir = case_dir / ATTEMPTS_DIR / str(n)
            attempt_dir.mkdir(parents=True)  # a new folder: an attempt is never overwritten
            record = self.generate_bpmngen(case_id, description_path, knowledge, attempt_dir)
            sha = file_sha256(attempt_dir / self.request_path)
            first_sha = first_sha or sha
            if sha and sha != first_sha:
                raise GeneratorSetupError(f"case {case_id}: the Ollama request of attempt {n} differs from an "
                                          f"earlier attempt (SHA-256 {sha} vs {first_sha})")
            usable = self.valid_after_rescue(record, attempt_dir / self.bpmn_file)
            attempts.append({"attempt": n, "generation_succeeded": record["generation_succeeded"],
                             "valid": record["valid"], "valid_after_rescue": usable,
                             "timed_out": record.get("timed_out"), "context_limit_hit": record.get("context_limit_hit"),
                             "seconds": (record.get("bpmngen") or {}).get("seconds"), "request_sha256": sha})
            if usable:
                return self.finish_case(case_dir, attempt_dir, record, attempts, "valid_after_rescue")
        return self.finish_case(case_dir, attempt_dir, record, attempts, "max_attempts_reached")

    def finish_case(self, case_dir: Path, chosen_dir: Path, record: dict, attempts: list[dict], stop: str) -> dict:
        """Copy the chosen attempt to the case folder (where the evaluator reads it) and write attempts.json; the
        case's validation.json is written last. Its validator part is recomputed on the case folder's copy, so the
        record is the one a single generator call writes there today (a parse error names the file path)."""
        for name in (self.knowledge_file, self.bpmn_file):
            if (chosen_dir / name).exists():
                shutil.copyfile(chosen_dir / name, case_dir / name)
        bpmngen_dir = chosen_dir / self.request_path.parent
        if bpmngen_dir.exists():
            shutil.copytree(bpmngen_dir, case_dir / self.request_path.parent)
        if record["generation_succeeded"]:
            record = record | self.validator.validate(case_dir / self.bpmn_file)
        summary = {"max_attempts": self.max_attempts, "chosen_attempt": int(chosen_dir.name), "stop_reason": stop,
                   "attempts": attempts}
        (case_dir / ATTEMPTS_FILE).write_text(json.dumps(summary, indent=2), encoding="utf-8")
        (case_dir / self.validation_file).write_text(json.dumps(record, indent=2), encoding="utf-8")
        return record


class UnloadFailed(Exception):
    """An unload (--fresh) raised; entry is its record (model_gone false), __cause__ the original error."""

    def __init__(self, entry: dict):
        super().__init__(entry["error"])
        self.entry = entry


class PsRecordingClient:
    """Passes every request to the Ollama client unchanged and keeps the last /api/ps answer (the loaded models), so
    the unload can be recorded without changing scripts/debug_single_case.py (part of the frozen C3 v2 hashes) and
    without an extra request."""

    def __init__(self, client):
        self.client = client
        self.last_ps_models = None   # names listed by the last /api/ps answer; None = never asked

    def post(self, *args, **kwargs):
        return self.client.post(*args, **kwargs)

    def get(self, path, *args, **kwargs):
        response = self.client.get(path, *args, **kwargs)
        if path == "/api/ps":
            self.last_ps_models = [m.get("name") for m in response.json().get("models", [])]
        return response


def recorded_unload(view: dict, client, event: str) -> dict:
    """--fresh: unload_model (unchanged), and its record for run_info.json: event, UTC time, the last /api/ps answer
    and model_gone (/api/ps listed no model). A failed unload raises UnloadFailed with model_gone false, so the caller
    records it and then stops as before."""
    import httpx
    from scripts.debug_single_case import unload_model
    # the same client unload_model makes itself when none is given
    recorder = PsRecordingClient(client or httpx.Client(base_url=view["model"]["ollama_url"], timeout=60))
    try:
        unload_model(view, client=recorder)
    except Exception as e:
        raise UnloadFailed({"event": event, "at": now(), "model_gone": False, "api_ps_models": recorder.last_ps_models,
                            "error": f"{type(e).__name__}: {e}"}) from e
    return {"event": event, "at": now(), "model_gone": recorder.last_ps_models == [],
            "api_ps_models": recorder.last_ps_models}


def add_unload_record(folder: RunFolder, condition: str, entry: dict) -> None:
    """Append one unload record to the condition's current part in run_info.json ("unloads")."""
    info = folder.read_info()
    info["conditions"][condition]["parts"][-1].setdefault("unloads", []).append(entry)
    folder._write(info)


def run_condition(view: dict, folder: RunFolder, condition: str, agent_llm=None, think_llm=None,
                  bpmngen_factory=None, fresh: bool = False, ollama_client=None,
                  mediation_only: bool = False, c3_version: str = "v2",
                  requirement_retry: bool = False, verifier_promotion: bool = False,
                  quote_ellipsis_tolerant: bool = False) -> list[dict]:
    """One condition for the view's one case. bpmngen_factory(view, logger) replaces the real generator (tests).
    fresh: unload the model from Ollama first (empty prompt cache); for C3 also after the mediation, before generator
    attempt 1 (not with mediation_only); ollama_client replaces the real client (tests).
    mediation_only (C3 only): no generator setup check and no generator call; only the mediation file is written.
    c3_version: "v2" (default) or "v3" (C3 only; checked by prepare).
    requirement_retry: F5 (C3 v2 only, development runs; checked by prepare); off = unchanged.
    verifier_promotion: step h2 (C3 v2 only, development runs; checked by prepare); off = unchanged.
    quote_ellipsis_tolerant: fix 2 (C3 v2 only, development runs; checked by prepare); off = unchanged."""
    if mediation_only and condition != "C3":
        raise ValueError(f"--mediation-only is only for C3, not {condition}")
    folder.check_can_start(condition)
    c3b_sources = {c: check_c3b_ready(view, folder, c) for c in view["cases"]["ids"]} if condition == C3B else None
    part = folder.next_part(condition)
    logger = RunLogger(project_path(view["paths"]["logs"]), condition, folder.run_id, part)
    first_unload = None   # --fresh: the unload before the condition, written into the part once it is started
    if fresh:
        try:
            first_unload = recorded_unload(view, ollama_client, UNLOAD_BEFORE_CONDITION)
        except UnloadFailed as e:   # recorded as model_gone false in a part marked interrupted, then the run stops
            folder.start_part(condition, part, logger.log_path)
            add_unload_record(folder, condition, e.entry)
            folder.end_part(condition, [], interrupted=f"unload before the condition failed: {e.__cause__!r}")
            raise e.__cause__
    llms = {role: agent_llm for role in MEDIATION_ROLES} if condition == "C3" else None
    runner = Study2Runner(view, condition, logger, folder.condition_dir(condition), llms,
                          bpmngen=bpmngen_factory(view, logger) if bpmngen_factory else None,
                          generator_digest=folder.settings.get("generator_digest"), think_llm=think_llm,
                          mediation_only=mediation_only, c3_version=c3_version,
                          requirement_retry=requirement_retry and condition == "C3",
                          verifier_promotion=verifier_promotion and condition == "C3",
                          quote_ellipsis_tolerant=quote_ellipsis_tolerant and condition == "C3")
    if c3b_sources:
        runner.c3b_sources = c3b_sources
    if fresh and condition == "C3":
        def unload_after_mediation() -> None:
            try:
                entry = recorded_unload(view, ollama_client, UNLOAD_AFTER_MEDIATION)
            except UnloadFailed as e:   # recorded as model_gone false, then the run stops as before
                add_unload_record(folder, condition, e.entry)
                raise e.__cause__
            add_unload_record(folder, condition, entry)
        runner.unload_before_generator = unload_after_mediation
    if not bpmngen_factory and not mediation_only:
        runner.generator.check_setup()
    folder.start_part(condition, part, logger.log_path)
    if first_unload:
        add_unload_record(folder, condition, first_unload)
    try:
        records = runner.run_all()
    except RunInterrupted as e:
        folder.end_part(condition, [], interrupted=str(e))
        raise
    folder.end_part(condition, records)
    return records


def prepare(config: dict, case_id: str, run_id: str, conditions: list[str],
            frozen: str | None = None, mediation_only: bool = False, c3_version: str = "v2",
            requirement_retry: bool = False, verifier_promotion: bool = False,
            quote_ellipsis_tolerant: bool = False) -> tuple[dict, str]:
    """Every check that needs no Ollama; returns (view, frozen SHA-256).
    config: already with --cases-dir applied (with_cases_dir); mediation_only needs conditions == ["C3"];
    c3_version "v3" needs C3 among the conditions and the stored v3 hashes; requirement_retry (F5) and
    verifier_promotion (step h2) and quote_ellipsis_tolerant (fix 2) each need C3, C3 v2 and a run id that is not a pass id (check_dev_only_flag)."""
    if mediation_only and conditions != ["C3"]:
        raise ValueError(f"--mediation-only needs --conditions C3 (only), not {conditions}")
    check_case(config, case_id)
    check_c3_v2_frozen(config)
    check_c3_version(config, c3_version, conditions)
    check_requirement_retry(run_id, conditions, c3_version, requirement_retry)
    check_dev_only_flag("--verifier-promotion", run_id, conditions, c3_version, verifier_promotion)
    check_dev_only_flag("--quote-ellipsis-tolerant", run_id, conditions, c3_version, quote_ellipsis_tolerant)
    if config["generator"]["type"] != "bpmngen":
        raise ValueError(f"generator.type must be 'bpmngen' (Study 1's harness), not {config['generator']['type']!r}")
    unknown = [c for c in conditions if c not in CONDITIONS + OPTIONAL_CONDITIONS]
    if unknown or not conditions:
        raise ValueError(f"conditions must be from {CONDITIONS + OPTIONAL_CONDITIONS}, not {conditions}")
    if C3B in conditions and "C3" in conditions and conditions.index(C3B) < conditions.index("C3"):
        raise ValueError("C3b reads the run's C3 mediation file: C3 must come before C3b")
    check_run_id(config, run_id)
    check_smoke_frozen(config, frozen, run_id)
    sha = load_frozen(config, case_id, frozen)
    check_main_frozen(config, frozen)
    return run_view(config, case_id, frozen), sha


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Study 2: C1, C2 and C3 for one case or variant id.")
    parser.add_argument("--case", required=True, help="case or variant id, e.g. 01.1")
    parser.add_argument("--run-id", required=True, help="new run id (an existing run is never overwritten)")
    parser.add_argument("--conditions", default=",".join(CONDITIONS), help="comma-separated (default C1,C2,C3; C3b, the "
                                                                          "sensitivity analysis, only if named)")
    parser.add_argument("--repetition", type=int, default=1, help="repetition number (default 1)")
    parser.add_argument("--frozen", help="frozen SR file (default study2_run.frozen_retrieval; manifest = same name "
                                         "with _manifest.json)")
    parser.add_argument("--fresh", action="store_true",
                        help="unload the model from Ollama before each condition and, in C3, after the mediation "
                             "(empty prompt cache before generator attempt 1); default off")
    parser.add_argument("--cases-dir", help="folder with <id>/description.txt (default paths.cases)")
    parser.add_argument("--mediation-only", action="store_true",
                        help="only with --conditions C3: mediation only, no generator (writes C3/mediation/<id>.json)")
    parser.add_argument("--c3-version", choices=C3_VERSIONS, default=None,
                        help="C3 mediation version (default study2_run.c3_version = v2; v3 only for Part B)")
    parser.add_argument("--requirement-retry", action="store_true",
                        help="F5: one retry of a requirement that failed the code checks (C3 v2, development runs "
                             "only; default study2_run.requirement_retry = off)")
    parser.add_argument("--verifier-promotion", action="store_true",
                        help="step h2: an IF item still not_stated whose closest_sentence is verbatim in the "
                             "description goes once to the existing verifier (C3 v2, development runs only; "
                             "default study2_run.verifier_promotion = off)")
    parser.add_argument("--quote-ellipsis-tolerant", action="store_true",
                        help="fix 2: a description quote with an ellipsis counts if every fragment (>= 4 words) is "
                             "found, in order (C3 v2, development runs only; default "
                             "study2_run.quote_ellipsis_tolerant = off)")
    args = parser.parse_args(argv)
    try:
        check_repetition(args.run_id, args.repetition)   # before anything is read or written
    except ValueError as e:
        sys.exit(f"Not started: {e}")
    conditions = [c.strip() for c in args.conditions.split(",") if c.strip()]
    try:
        config = with_cases_dir(load_config(), args.cases_dir)
        c3_version = args.c3_version or config["study2_run"]["c3_version"]
        requirement_retry = bool(args.requirement_retry or config["study2_run"]["requirement_retry"])
        verifier_promotion = bool(args.verifier_promotion or config["study2_run"]["verifier_promotion"])
        quote_ellipsis_tolerant = bool(args.quote_ellipsis_tolerant
                                       or config["study2_run"]["quote_ellipsis_tolerant"])
        check_part_b(config, args.run_id, args.case, conditions, c3_version, args.fresh, args.frozen, args.cases_dir)
        view, frozen_sha = prepare(config, args.case, args.run_id, conditions, args.frozen, args.mediation_only,
                                   c3_version, requirement_retry, verifier_promotion, quote_ellipsis_tolerant)
        ollama = ollama_settings(view)    # model digest and server settings, checked
        expected = str(config["study2_gdpr"]["ollama_version"])
        if ollama.get("ollama_version") != expected:
            raise ValueError(f"Ollama is {ollama.get('ollama_version')!r}, study2_gdpr.ollama_version is {expected!r}")
        settings = (ollama | bpmngen_file_settings(view, args.run_id) | bpmngen_library_settings(view)
                    | {"c3_version": c3_version, "c3_v2_hashes": c3_v2_fingerprint(config),
                       "frozen_retrieval": view["paths"]["frozen_retrieval"], "frozen_sha256": frozen_sha,
                       "think_calls": list(config["study2_run"]["think_calls"]), "fresh": args.fresh,
                       "max_generator_attempts": config["study2_run"]["max_generator_attempts"]}
                    | git_state()
                    | ({"cases_dir": args.cases_dir} if args.cases_dir is not None else {})
                    | ({"mediation_only": True} if args.mediation_only else {})
                    | ({"requirement_retry": True} if requirement_retry else {})
                    | ({"verifier_promotion": True} if verifier_promotion else {})
                    | ({"quote_ellipsis_tolerant": True} if quote_ellipsis_tolerant else {})
                    | ({"c3_v3_hashes": c3_v3_fingerprint(config)} if c3_version == C3_V3 else {}))
        folder = RunFolder(view, args.run_id, args.repetition, settings)
        check_same_as_reference(config, folder.settings, args.run_id)
        check_not_existing(view, folder, conditions, args.case)
        agent_llm = create_llm(view, "relevance", {}) if "C3" in conditions else None
        think_llm = None
        if "C3" in conditions:
            from scripts.oracle_o2 import thinking_llm
            think_llm = thinking_llm(config)
    except (FileExistsError, FileNotFoundError, ValueError, RuntimeError) as e:
        sys.exit(f"Not started: {e}")
    for condition in conditions:
        print(f"Run {args.run_id} | condition {condition} | case {args.case} | frozen {view['paths']['frozen_retrieval']}")
        try:
            records = run_condition(view, folder, condition, agent_llm, think_llm, fresh=args.fresh,
                                    mediation_only=args.mediation_only, c3_version=c3_version,
                                    requirement_retry=requirement_retry, verifier_promotion=verifier_promotion,
                                    quote_ellipsis_tolerant=quote_ellipsis_tolerant)
        except (FileNotFoundError, GeneratorSetupError) as e:
            sys.exit(f"Not started: {e}")
        except RunInterrupted as e:
            sys.exit(f"Run interrupted, {e}\nNothing is overwritten; start again with a new --run-id.")
        if args.mediation_only:
            for r in records:
                print(f"{r['case_id']:<6}mediation file {r['mediation_file']}  errors {len(r['errors'])}")
        else:
            print_summary(records)


if __name__ == "__main__":
    main()
