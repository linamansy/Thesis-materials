"""Load config.yaml so that every other file reads its settings from one place."""

import os
from pathlib import Path

import yaml

# The project root is the folder that contains src/ and config.yaml.
PROJECT_ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = PROJECT_ROOT / "config.yaml"

# Safety switch: when this environment variable is "1", the LLM provider is always "mock",
# whatever config.yaml says, and the generator is the legacy JSON generator. The test suite sets it
# (tests/conftest.py), so tests can never call a real API, Ollama or BPMNGen.
FORCE_MOCK_VARIABLE = "THESIS_FORCE_MOCK"

# Second safety switch: when this environment variable names a folder, every path in config.yaml that starts with
# "results/" is moved into that folder. The test suite sets it to a temporary folder (tests/conftest.py), so tests
# (and the run_experiment.py processes they start) never write into the real results/.
RESULTS_DIR_VARIABLE = "THESIS_RESULTS_DIR"
RESULTS_PREFIX = "results/"

# Third switch (FIX_LOG M68): which study the final pipeline (final_run block) runs. Not set or "final" = the final
# study, unchanged. "other_areas" = the extra study: the keys of config.yaml other_areas_run replace the same keys of
# final_run (nested blocks key by key); everything not listed there stays final_run's.
STUDY_VARIABLE = "THESIS_STUDY"
STUDY_BLOCKS = {"other_areas": "other_areas_run", "gemma": "gemma_run",   # gemma: FIX_LOG M91, src/gemma_run.py
               "gripl_a": "gripl_a_run", "gripl_b": "gripl_b_run"}               # GRIPL-v2 Parts A and B: FIX_LOG M101


def merge_over(base: dict, changes: dict) -> dict:
    """A copy of base where every key of changes replaces base's key; dictionaries are merged key by key."""
    merged = dict(base)
    for key, value in changes.items():
        merged[key] = merge_over(base[key], value) if isinstance(value, dict) and isinstance(base.get(key), dict) else value
    return merged


def apply_study(config: dict, study: str | None) -> dict:
    """Switch final_run to the named study (see STUDY_VARIABLE). Raises ValueError for an unknown name."""
    if not study or study == "final":
        return config
    if study not in STUDY_BLOCKS:
        raise ValueError(f"unknown {STUDY_VARIABLE}={study!r}; known: final, {', '.join(STUDY_BLOCKS)}")
    config["final_run"] = merge_over(config["final_run"], config[STUDY_BLOCKS[study]])
    return config


def load_config(config_path: Path = CONFIG_PATH) -> dict:
    """Read the YAML configuration file and return it as a dictionary."""
    with open(config_path, encoding="utf-8") as f:
        config = yaml.safe_load(f)
    config = apply_study(config, os.environ.get(STUDY_VARIABLE))
    if os.environ.get(FORCE_MOCK_VARIABLE) == "1":
        config["model"]["provider"] = "mock"
        # Tests never start BPMNGen/Ollama: they use the legacy JSON generator with mock answers.
        # (BPMNGenGenerator has its own tests with a fake harness, see tests/test_bpmngen_generator.py.)
        config["generator"]["type"] = "json_builder"
    results_dir = os.environ.get(RESULTS_DIR_VARIABLE)
    if results_dir:
        config["paths"] = {key: str(Path(results_dir) / value[len(RESULTS_PREFIX):])
                           if isinstance(value, str) and value.startswith(RESULTS_PREFIX) else value
                           for key, value in config["paths"].items()}
    return config


def project_path(relative_path: str) -> Path:
    """Turn a path from config.yaml (relative to the project root) into a full path."""
    return PROJECT_ROOT / relative_path
