"""The C3s knowledge block (docs/prereg_mediation_simple_18nov.md section 4): what the generator gets in C3s.

Two lists in retrieval order, always both headings: "applies" with what the business must do, "may apply" written
as "If <open condition>, <what the business must do>". "does not apply" is left out. The layout comes from
prompts/c3s_block_template.json (pre-registered SHA-256). The block only describes; it never instructs the generator.
"""

import json
from pathlib import Path

from src.mediation.c3s_checks import APPLIES, MAY_APPLY


def load_template(path: Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def lower_first(text: str) -> str:
    return text[:1].lower() + text[1:] if text else text


def build_block(results: list[dict], template: dict) -> str:
    applies, may = [], []
    for r in results:
        requirement = r["requirement"] or template["no_requirement"]
        if r["label"] == APPLIES:
            applies.append(template["applies_line"].format(passage_id=r["passage_id"], requirement=requirement))
        elif r["label"] == MAY_APPLY:
            missing = r["missing"].rstrip(" .")
            may.append(template["may_apply_line"].format(passage_id=r["passage_id"], missing=lower_first(missing),
                                                         requirement_lower=lower_first(requirement)))
    return template["block"].format(applies="\n".join(applies) or template["empty"],
                                    may_apply="\n".join(may) or template["empty"])
