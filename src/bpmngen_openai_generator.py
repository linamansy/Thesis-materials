"""BPMNGenOpenAIGenerator: the generator of the final pipeline (docs/FIX_LOG.md Milestone 51): BPMNGen's OWN OpenAI
class (tools/ai/openai, class ChatGPT) with gpt-6-luna, run through the same harness as Study 1 (route A, Milestone 40).

Same idea as BPMNGenGenerator and the same files per case (knowledge_block.txt, bpmngen/, generated.bpmn); only what
talks to the model differs:
  - the harness gets --provider openai (it wraps the ChatGPT object's own responses.create call to RECORD the exact
    request and answer; the request is sent unchanged, BPMNGen sends no temperature, so the model's default runs);
  - no Ollama URL, no think switch, no num_ctx; the API key comes from the environment (OPENAI_API_KEY, loaded from
    .env by the runner, never written anywhere);
  - the request check: BPMNGen's request must have model = final_run.generator.model, no temperature, stream false,
    and exactly BPMNGen's three fixed system messages (SHA-256 each, config.yaml final_run.generator). Any
    difference stops the run as a setup error (GeneratorSetupError), never a model result;
  - API trouble (rate limit, connection, timeout, bad key) stops the run so the case can be resumed.
Everything else (the 15-minute timeout with process-tree kill, cut-off = failed generation, the single log record per
case) is BPMNGenGenerator's. config.yaml's generator / model blocks (Study 1 and 2) are not read or changed.
"""

import copy
import hashlib
import json
from typing import Callable

from src.bpmngen_generator import UNAVAILABLE_MARKERS, BPMNGenGenerator, GeneratorSetupError, run_with_tree_kill
from src.logger import RunLogger

OPENAI_UNAVAILABLE_MARKERS = UNAVAILABLE_MARKERS + (
    "APIConnectionError", "APITimeoutError", "RateLimitError", "InternalServerError", "AuthenticationError",
    "OPENAI_API_KEY is not set", "insufficient_quota", "status 429", "status 500", "status 502", "status 503")


def view_for_openai(config: dict) -> dict:
    """A copy of config in which the generator and model blocks describe BPMNGen's OpenAI class, so the parent class
    can be initialised unchanged. The real config.yaml blocks are not touched."""
    spec = config["final_run"]["generator"]
    view = copy.deepcopy(config)
    view["model"] = view["model"] | {"provider": "openai", "name": spec["model"], "ollama_url": "(OpenAI)",
                                     "think": False, "num_ctx": None,
                                     "bpmngen_module": spec["bpmngen_module"], "bpmngen_class": spec["bpmngen_class"]}
    view["generator"] = view["generator"] | {"timeout_seconds": spec["timeout_seconds"],
                                             "expected": {"temperature": spec["expected_temperature"],
                                                          "system_prompt_sha256": None}}
    return view


class BPMNGenOpenAIGenerator(BPMNGenGenerator):
    unavailable_markers = OPENAI_UNAVAILABLE_MARKERS
    service = "OpenAI"

    def __init__(self, config: dict, logger: RunLogger, runner: Callable = run_with_tree_kill):
        super().__init__(view_for_openai(config), logger, runner=runner)
        spec = config["final_run"]["generator"]
        self.expected_system_hashes = list(spec["expected_system_prompt_sha256"])
        self.expected_temperature = spec["expected_temperature"]

    def command(self, description_file, knowledge_file, out_dir) -> list[str]:
        f = self.files
        return [self.npx, "ts-node", "--cwdMode", "--transpile-only", str(self.harness),
                "--description", str(description_file), "--knowledge", str(knowledge_file), "--out", str(out_dir),
                *self.harness_settings(), "--provider", "openai", "--label", self.knowledge_label,
                "--request-file", f["request"], "--raw-file", f["raw"], "--thinking-file", f["thinking"],
                "--cleaned-file", f["cleaned"], "--validation-file", f["validation"], "--meta-file", f["meta"],
                "--bpmn-file", f["bpmn"]]

    def check_request(self, request: dict) -> None:
        systems = [m["content"] for m in request.get("input", []) if m.get("role") == "system"]
        found = {"model": request.get("model"), "temperature": request.get("temperature"),
                 "stream": request.get("stream"),
                 "system_prompt_sha256": [hashlib.sha256(s.encode("utf-8")).hexdigest() for s in systems]}
        expected = {"model": self.model, "temperature": self.expected_temperature, "stream": False,
                    "system_prompt_sha256": self.expected_system_hashes}
        different = {key: (found[key], expected[key]) for key in expected if found[key] != expected[key]}
        if different:
            raise GeneratorSetupError(f"BPMNGen's OpenAI request differs from config.yaml final_run.generator "
                                      f"(found, expected): {different}")

    def _log(self, case_id: str, meta: dict, request: dict | None, raw_output: str, thinking: str) -> None:
        self.logger.log_call(
            case_id=case_id, component=type(self).__name__,
            model=meta.get("openai_model_reported") or self.model, temperature=meta.get("temperature"),
            prompt=json.dumps(request.get("input") if request else None, ensure_ascii=False),
            raw_output=raw_output, parsed_output={**meta, "thinking_detected": False, "raw_thinking": thinking},
            valid_json=bool(meta.get("valid")), retries=0, duration_seconds=meta.get("seconds"),
            finish_reason=meta.get("done_reason"), model_digest=None)
