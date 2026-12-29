"""C3 version fingerprint: SHA-256 of everything that makes up a C3 mediation prompt or the C3 knowledge block
(fix C2, 19 Oct 2026). Used by tests/test_c3_frozen.py and the preflight check.

C3 v1 = the mediation used for Study 1 (git tag c3-v1-study1 = commit aa1ca1e, the code that ran Study 1).
Its hashes are stored in the file named by config.yaml mediation.c3_hashes_file; mediation.c3_version names the
frozen version. Fingerprinted, per item:
  prompt:<agent>       the agent's prompt template file (prompts/relevance|applicability|requirement_prompt.txt)
  schema:<agent>       the agent's JSON output schema, which is pasted into its prompt ({schema})
  json_retry_note      the note added after an invalid answer (prompts/json_retry_note.json)
  c3_block_template    the C3 knowledge block layout (prompts/c3_block_template.json, without its comments)
Text is hashed after normalising line endings to "\\n", so a Windows checkout (CRLF) gives the same hashes.
"""

import hashlib
import json

from src.agents.applicability_agent import ApplicabilityAgent
from src.agents.relevance_agent import RelevanceAgent
from src.agents.requirement_agent import RequirementAgent
from src.config import project_path
from src.prompt_texts import load_c3_block_template, load_json_retry_note

AGENTS = {"relevance": RelevanceAgent, "applicability": ApplicabilityAgent, "requirement": RequirementAgent}


def text_sha256(text: str) -> str:
    return hashlib.sha256(text.replace("\r\n", "\n").encode("utf-8")).hexdigest()


def c3_fingerprint(config: dict) -> dict[str, str]:
    """{item: sha256} for the current files and code."""
    fingerprint = {}
    for name, agent in AGENTS.items():
        template = project_path(config["paths"][agent.prompt_key]).read_text(encoding="utf-8")
        fingerprint[f"prompt:{name}"] = text_sha256(template)
        fingerprint[f"schema:{name}"] = text_sha256(json.dumps(agent.output_schema.model_json_schema(), indent=2))
    fingerprint["json_retry_note"] = text_sha256(load_json_retry_note(config))
    fingerprint["c3_block_template"] = text_sha256(json.dumps(load_c3_block_template(config), sort_keys=True,
                                                              ensure_ascii=False))
    return dict(sorted(fingerprint.items()))


def frozen_fingerprint(config: dict) -> dict:
    """The stored hashes of the frozen version named in config.yaml (mediation.c3_version)."""
    data = json.loads(project_path(config["mediation"]["c3_hashes_file"]).read_text(encoding="utf-8"))
    if data["version"] != config["mediation"]["c3_version"]:
        raise ValueError(f"{config['mediation']['c3_hashes_file']} holds C3 {data['version']}, but config.yaml "
                         f"names {config['mediation']['c3_version']}")
    return data


def changed_items(config: dict) -> list[str]:
    """Items whose current hash differs from the frozen version (empty = C3 unchanged)."""
    frozen = frozen_fingerprint(config)["hashes"]
    current = c3_fingerprint(config)
    return sorted(k for k in set(frozen) | set(current) if frozen.get(k) != current.get(k))


# ---------- C3 v2 (Study 2) ----------
# C3 v2 = the mediation of Study 2 (src/orchestrator_v2.py), frozen like v1: its hashes are in the file named by
# config.yaml study2_run.c3_hashes_file; study2_run.c3_version names the version. Fingerprinted, per item:
#   prompt:<call>        each C3 v2 prompt template file (config.yaml paths.<call>_prompt_v2)
#   schema:<call>        each call's JSON output schema as pasted into its prompt (BaseAgent.model_schema); for the
#                        split, one schema per law in config.yaml c3_v2.roles (the allowed role names differ per law)
#   config:c3_v2         the c3_v2 section of config.yaml (role lines pasted into the split prompt, word lists)
#   json_retry_note      the note added after an invalid answer (shared with v1)
#   c3_block_template_v2 the C3 v2 knowledge block layout (prompts/c3_block_template_v2.json, without its comments)
#   code:<file>          the requirement checker code (RequirementCheckerV2) and the scripts the run imports
V2_CALL_PROMPTS = {"relevance": "relevance_prompt_v2", "split": "applicability_split_prompt_v2",
                   "check_if": "applicability_check_prompt_v2", "second_look": "applicability_second_look_prompt_v2",
                   "verifier": "applicability_verifier_prompt_v2", "event_check": "applicability_event_check_prompt_v2",
                   "requirement": "requirement_prompt_v2"}
V2_CODE_FILES = ["src/mediation/requirement_checker_v2.py",
                 # imported by the real Study 2 run (src/run_study2.py), transitively; never moved, only hashed
                 "scripts/oracle_o2.py", "scripts/debug_single_case.py", "scripts/debug_mediation_on_passages.py",
                 "src/run_variant_01_1.py"]


def v2_schemas(config: dict) -> dict[str, dict]:
    """{call: JSON schema} as each C3 v2 call pastes it into its prompt."""
    from types import SimpleNamespace

    from src.agents import applicability_agent_v2 as app
    from src.agents.base_agent import BaseAgent
    from src.agents.relevance_agent_v2 import RelevanceAgentV2
    from src.agents.requirement_agent_v2 import RequirementAgentV2

    def schema(agent_class, output_schema=None) -> dict:
        holder = SimpleNamespace(output_schema=output_schema or agent_class.output_schema,
                                 json_format=agent_class.json_format)
        return BaseAgent.model_schema(holder)

    schemas = {"relevance": schema(RelevanceAgentV2), "check_if": schema(app.CheckIfCallV2),
               "second_look": schema(app.SecondLookCallV2), "verifier": schema(app.VerifierCallV2),
               "event_check": schema(app.EventVerifierCallV2), "requirement": schema(RequirementAgentV2)}
    for law, roles in config["c3_v2"]["roles"].items():
        schemas[f"split:{law}"] = schema(app.SplitCallV2, app.split_schema(tuple(roles["names"])))
    return schemas


def c3_v2_fingerprint(config: dict) -> dict[str, str]:
    """{item: sha256} for the current C3 v2 files and code."""
    fingerprint = {f"prompt:{name}": text_sha256(project_path(config["paths"][key]).read_text(encoding="utf-8"))
                   for name, key in V2_CALL_PROMPTS.items()}
    fingerprint |= {f"schema:{name}": text_sha256(json.dumps(s, indent=2)) for name, s in v2_schemas(config).items()}
    fingerprint["config:c3_v2"] = text_sha256(json.dumps(config["c3_v2"], sort_keys=True, ensure_ascii=False))
    fingerprint["json_retry_note"] = text_sha256(load_json_retry_note(config))
    fingerprint["c3_block_template_v2"] = text_sha256(json.dumps(load_c3_block_template(config, "c3_block_template_v2"),
                                                                 sort_keys=True, ensure_ascii=False))
    fingerprint |= {f"code:{path}": text_sha256(project_path(path).read_text(encoding="utf-8"))
                    for path in V2_CODE_FILES}
    return dict(sorted(fingerprint.items()))


def frozen_v2_fingerprint(config: dict) -> dict:
    """The stored hashes of the Study 2 C3 version named in config.yaml (study2_run.c3_version)."""
    run = config["study2_run"]
    data = json.loads(project_path(run["c3_hashes_file"]).read_text(encoding="utf-8"))
    if data["version"] != run["c3_version"]:
        raise ValueError(f"{run['c3_hashes_file']} holds C3 {data['version']}, but config.yaml study2_run names "
                         f"{run['c3_version']}")
    return data


def changed_v2_items(config: dict) -> list[str]:
    """C3 v2 items whose current hash differs from the frozen hashes (empty = C3 v2 unchanged)."""
    frozen = frozen_v2_fingerprint(config)["hashes"]
    current = c3_v2_fingerprint(config)
    return sorted(k for k in set(frozen) | set(current) if frozen.get(k) != current.get(k))
