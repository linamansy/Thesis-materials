"""The Gemma study (FIX_LOG Milestone 91): the final pipeline with EVERY model call on one open model in Ollama.

Lina's decision (17 Dec 2026): Gemma 4 26B-A4B (Ollama tag gemma4:26b) replaces gpt-6-luna in BOTH places, the split
mediation (ApplicabilityAgentS, RequirementAgentS) and the BPMN generator, as Study 1 ran everything on qwen3:8b. Only
the model changes: the same 27 final cases, the same frozen J2 paragraphs, the same mediation prompts and code checks,
the same C3 block layout, the same neutral label. It runs on a GPU PC with Ollama (config.yaml gemma_run.generator).

Switched on with the environment variable THESIS_STUDY=gemma (src/config.py merges config.yaml gemma_run over
final_run). Without it nothing here is used and the final study runs exactly as before.

    generator   BPMNGen's own Ollama class (tools/ai/opensource, OpenSourceLLM), the class Study 1 used, through the same
                harness and BPMNGenGenerator: BPMNGen's fixed temperature 0.3, its num_ctx 16384, its own system
                prompt for open models (SHA-256 checked on every request), Ollama's think:false added by the harness
    mediation   OllamaLLM with Study 1's agent settings (config.yaml llm: temperature 0, max_tokens 8192, retries) and
                seed = final_run.mediation_seed (42); thinking off; no prompt change
    model file  the exact Ollama file (digest) and the Ollama version are read once per run part (GET /api/tags and
                /api/version, no model call) and stored in run_info.json; a later part or another repetition with
                another file is refused, so all three repetitions use one model file
"""

import copy
import json

import httpx

from src.bpmngen_generator import BPMNGenGenerator, installed_ollama_digest
from src.config import project_path
from src.llm.base_llm import LLMUnavailableError
from src.logger import RunLogger


def is_ollama_study(config: dict) -> bool:
    """True when the final pipeline runs on Ollama (THESIS_STUDY=gemma), False for the final and other-areas studies."""
    return config["final_run"]["generator"].get("provider") == "ollama"


def ollama_view(config: dict) -> dict:
    """A copy of config whose model / generator / llm blocks describe the Gemma setup, so Study 1's classes
    (BPMNGenGenerator, OllamaLLM) can be used unchanged. The real config.yaml blocks are not touched."""
    spec = config["final_run"]["generator"]
    view = copy.deepcopy(config)
    view["model"] = view["model"] | {"provider": "ollama", "name": spec["model"], "ollama_url": spec["ollama_url"],
                                     "ollama_model_digest": None, "num_ctx": spec["num_ctx"], "think": spec["think"],
                                     "bpmngen_module": spec["bpmngen_module"], "bpmngen_class": spec["bpmngen_class"]}
    view["generator"] = view["generator"] | {
        "timeout_seconds": spec["timeout_seconds"],
        "expected": {"temperature": spec["expected_temperature"],
                     "system_prompt_sha256": spec["expected_system_prompt_sha256"][0]}}
    view["llm"] = view["llm"] | {"seed": config["final_run"]["mediation_seed"]}
    return view


def ollama_generator(config: dict, logger: RunLogger, digest: str | None) -> BPMNGenGenerator:
    """BPMNGen's Ollama class on the Gemma model; digest goes into every log record."""
    return BPMNGenGenerator(ollama_view(config), logger, model_digest=digest)


def ollama_mediation_llm(config: dict, digest: str | None = None, client: httpx.Client | None = None):
    """The mediation client: OllamaLLM on the Gemma model with Study 1's agent settings and seed 42. With digest, it
    stops before its first call if the installed model file is another one (OllamaLLM.check_model)."""
    from src.llm.ollama_llm import OllamaLLM
    view = ollama_view(config)
    view["model"]["ollama_model_digest"] = digest
    return OllamaLLM.from_config(view, client=client)


def ollama_facts(config: dict, client: httpx.Client | None = None) -> dict:
    """The exact model file and the Ollama version (no model call). Raises LLMUnavailableError if Ollama is not
    reachable or the model is not downloaded."""
    spec = config["final_run"]["generator"]
    client = client or httpx.Client(timeout=config["model"]["ollama_info_timeout_seconds"])
    digest = installed_ollama_digest(spec["ollama_url"], spec["model"], client)
    if digest is None:
        raise LLMUnavailableError(f"model {spec['model']!r} is not downloaded in Ollama: run  ollama pull {spec['model']}")
    try:
        version = client.get(f"{spec['ollama_url'].rstrip('/')}/api/version").json().get("version")
    except httpx.TransportError as e:
        raise LLMUnavailableError(f"Ollama not reachable at {spec['ollama_url']}: {e}") from e
    return {"ollama_model_digest": digest, "ollama_version": version}


def check_other_repetitions(config: dict, facts: dict, run_id: str) -> None:
    """Refuse a run whose model file differs from one already used by another repetition of this study."""
    prefix = config["final_run"].get("run_id_prefix", "")
    for info_path in sorted(project_path(config["final_run"]["runs_dir"]).glob(f"{prefix}*/run_info.json")):
        if info_path.parent.name == run_id:
            continue
        stored = json.loads(info_path.read_text(encoding="utf-8")).get("ollama_model_digest")
        if stored and stored != facts["ollama_model_digest"]:
            raise ValueError(f"{info_path.parent.name} used model file {stored[:16]}..., the installed one is "
                             f"{facts['ollama_model_digest'][:16]}...: all repetitions must use the same file")


def describe_ollama(config: dict, client: httpx.Client | None = None) -> str:
    """One line for --check-only: the installed model file, or why it could not be read (not an error there)."""
    try:
        facts = ollama_facts(config, client)
        return f"Ollama {facts['ollama_version']}, {config['final_run']['generator']['model']} file " \
               f"{facts['ollama_model_digest'][:16]}..."
    except LLMUnavailableError as e:
        return f"Ollama not ready on this computer ({e}); needed only for the real run"
