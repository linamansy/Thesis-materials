"""C3 v3 fingerprint (docs/C3_V3_RULES.md rule 3): SHA-256 of everything that makes up C3 v3.

= every C3 v2 item (src/c3_version.c3_v2_fingerprint: prompts, schemas, the c3_v2 config section, retry note, block
template, hashed v2 code), plus
  config:c3_v3   the c3_v3 section of config.yaml (the fixed obligation retry note, the hashes file)
  code:<file>    ALL v3 code (V3_CODE_FILES) and the v2 code files v3 inherits or calls (INHERITED_V2_FILES)
The stored hashes are in the file named by config.yaml c3_v3.c3_hashes_file (tests/c3_v3_hashes.json).
Text is hashed after normalising line endings (src/c3_version.text_sha256).
"""

import json

from src.c3_version import c3_v2_fingerprint, text_sha256
from src.config import project_path

V3_CODE_FILES = ["src/agents/applicability_agent_v3.py", "src/orchestrator_v3.py", "src/c3_version_v3.py"]
INHERITED_V2_FILES = ["src/agents/applicability_agent_v2.py", "src/orchestrator_v2.py",
                      "src/agents/relevance_agent_v2.py", "src/agents/requirement_agent_v2.py",
                      "src/agents/base_agent.py", "src/mediation/resolver_v2.py",
                      "src/mediation/relevance_v2_checker.py", "src/mediation/requirement_checker_v2.py",
                      "src/mediation/applicability_resolver.py", "src/mediation/quote_checker.py",
                      "src/retrieval/text_processing.py", "src/orchestrator.py", "src/c3_version.py"]


def c3_v3_fingerprint(config: dict) -> dict[str, str]:
    """{item: sha256} for the current C3 v3 files and code."""
    fingerprint = dict(c3_v2_fingerprint(config))
    fingerprint["config:c3_v3"] = text_sha256(json.dumps(config["c3_v3"], sort_keys=True, ensure_ascii=False))
    fingerprint |= {f"code:{path}": text_sha256(project_path(path).read_text(encoding="utf-8"))
                    for path in V3_CODE_FILES + INHERITED_V2_FILES}
    return dict(sorted(fingerprint.items()))


def frozen_v3_fingerprint(config: dict) -> dict:
    """The stored C3 v3 hashes (config.yaml c3_v3.c3_hashes_file)."""
    data = json.loads(project_path(config["c3_v3"]["c3_hashes_file"]).read_text(encoding="utf-8"))
    if data["version"] != "v3":
        raise ValueError(f"{config['c3_v3']['c3_hashes_file']} holds C3 {data['version']}, not v3")
    return data


def changed_v3_items(config: dict) -> list[str]:
    """C3 v3 items whose current hash differs from the stored hashes (empty = C3 v3 unchanged)."""
    frozen = frozen_v3_fingerprint(config)["hashes"]
    current = c3_v3_fingerprint(config)
    return sorted(k for k in set(frozen) | set(current) if frozen.get(k) != current.get(k))
