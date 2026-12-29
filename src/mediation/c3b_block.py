"""C3bBlockBuilder: the knowledge block of C3b, by code only (NO LLM). C3b is a separate, labelled sensitivity
analysis, not one of the conditions C1/C2/C3.

C3b reads the C3 mediation file of the same run (results/runs/<run_id>/C3/mediation/<case>.json) and adds what C3
leaves out: the rules the resolver labelled Indeterminate. Nothing is mediated again; every text in the block is text
already in the mediation file.

  Part 1  the C3 block, unchanged (the mediation file's "knowledge_block"). If C3 has no requirement (its block is
          C1's text), part 1 is the C3 v2 block template with "(none)" as its requirement list (the v1 layout).
  Part 2  "RULES WITH UNCONFIRMED APPLICABILITY" (prompts/c3b_block_template.json): per rule one line
          "- [<passage id>] <split THEN>", then one line "  Unconfirmed: <text>" per IF item (role R1, scope S1,
          situations C1...; the resolver's IF items) whose status is not confirmed. The items of an "any" group
          (the split's group id and logic) are one unit, as in the resolver: no line if one item is confirmed,
          otherwise its not_stated items under "  Unconfirmed, any one of:" as "    - <text>" (a single one as a
          plain "Unconfirmed" line).

A rule qualifies if it is a main rule or sub-rule with label Indeterminate, no failed_step, duty_type other than
"none" and a non-empty THEN. Every other rule is excluded with its label (Applicable, also with an invalid requirement;
Applicable (conditional); Not applicable; No duty; Split invalid; Irrelevant; Mediation failed). At most max_rules
rules, ordered by frozen rank (main rule before its sub-rules); the rest are excluded as "over the cap".
If no rule qualifies, the C3b block is the C3 block byte for byte (c3b_equals_c3).

Structural checks (C3b only; the C3 mediation file and C3's block are never changed). They catch a broken split, so
that C3b never shows the generator an IF/THEN line that does not make sense. Check 2 runs before the cap, so the
cap refills from the next ranked rule (check 1, "IF restates THEN", was rejected on the dev cases and removed):
  2. "Member State duty": a rule is excluded if its THEN still contains "Member State(s) shall" (a duty of the
     legislator, not of an actor in the process).
  3. "or" item in an "all" group: if an item starting with the word "or" is in an "all" group, that group is written
     as an "any" group, always under the "Unconfirmed, any one of:" header (its not_stated items).
"""

import hashlib
import json
import re
from pathlib import Path

from src.config import project_path
from src.mediation.applicability_resolver import INDETERMINATE
from src.prompt_texts import load_c3_block_template, load_no_knowledge_text

ORDERS = ("frozen_rank",)   # the only ordering built (config.yaml study2_run.c3b.order)
OVER_CAP = "over the cap"
MEMBER_STATE_DUTY = "Member State duty"
MEMBER_STATE_SHALL = re.compile(r"\bMember States?\s+shall\b")
STARTS_WITH_OR = re.compile(r"\s*or\b", flags=re.I)


class C3bBlockBuilder:
    """Builds the C3b block from one C3 mediation file (parsed), with the included and excluded rule ids."""

    def __init__(self, c3_template: dict, template: dict, no_knowledge_text: str, max_rules: int,
                 order: str = "frozen_rank"):
        if order not in ORDERS:
            raise ValueError(f"study2_run.c3b.order must be one of {ORDERS}, not {order!r}")
        self.c3_template = c3_template          # prompts/c3_block_template_v2.json (C3's own layout)
        self.template = template                # prompts/c3b_block_template.json
        self.no_knowledge_text = no_knowledge_text
        self.max_rules = max_rules
        self.order = order

    @classmethod
    def from_config(cls, config: dict) -> "C3bBlockBuilder":
        settings = config["study2_run"]["c3b"]
        return cls(load_c3_block_template(config, "c3_block_template_v2"), load_template(settings["template"]),
                   load_no_knowledge_text(config), settings["max_rules"], settings["order"])

    # ---------- rules ----------

    @staticmethod
    def rules(mediation: dict) -> list[dict]:
        """Every rule of the mediation file, in frozen rank order, the main rule before its sub-rules:
        {id, passage_id, rank, label, failed_step, duty_type, then, conditions}."""
        rules = []
        for record in sorted(mediation["passages"], key=lambda r: r["rank"]):
            applicability = record.get("applicability") or {}
            split = applicability.get("split") or {}
            duty_type = applicability.get("duty_type")
            rules.append({"id": record["passage_id"], "passage_id": record["passage_id"], "rank": record["rank"],
                          "label": record["label"], "failed_step": record.get("failed_step"),
                          "duty_type": duty_type, "then": split.get("then"),
                          "conditions": applicability.get("conditions") or []})
            for sub in applicability.get("sub_rules") or []:
                rules.append({"id": f"{record['passage_id']}/{sub['id']}", "passage_id": record["passage_id"],
                              "rank": record["rank"], "label": sub.get("label"), "failed_step": sub.get("failed_step"),
                              "duty_type": duty_type, "then": sub.get("then"), "conditions": sub.get("conditions") or []})
        return rules

    @staticmethod
    def exclusion(rule: dict) -> str | None:
        """Why a rule does not qualify (None: it qualifies)."""
        if rule["label"] != INDETERMINATE:
            return str(rule["label"])
        if rule["failed_step"]:
            return f"failed_step {rule['failed_step']}"
        if rule["duty_type"] == "none":
            return "duty_type none"
        if not (rule["then"] or "").strip():
            return "empty THEN"
        return None

    def structural_exclusion(self, rule: dict) -> str | None:
        """Check 2 on a qualifying rule (None: it passes)."""
        if MEMBER_STATE_SHALL.search(rule["then"]):
            return MEMBER_STATE_DUTY
        return None

    # ---------- block ----------

    def build(self, mediation: dict) -> dict:
        """{block, c3_block, c3b_equals_c3, included: [rule ids], excluded: [{id, reason}]}."""
        included, excluded = [], []
        for rule in self.rules(mediation):
            reason = self.exclusion(rule)
            if reason is None:
                reason = self.structural_exclusion(rule)
            if reason is None and len(included) >= self.max_rules:
                reason = OVER_CAP
            if reason is None:
                included.append(rule)
            else:
                excluded.append({"id": rule["id"], "reason": reason})
        c3_block = mediation["knowledge_block"]
        if not included:
            block = c3_block
        else:
            part1 = c3_block
            if c3_block == self.no_knowledge_text:   # C3 has no requirement
                part1 = self.c3_template["block"].format(requirements=self.template["empty_requirements"])
            block = self.template["block"].format(c3_block=part1,
                                                  unconfirmed="\n".join(self.entry(rule) for rule in included))
        return {"block": block, "c3_block": c3_block, "c3b_equals_c3": block == c3_block,
                "included": [rule["id"] for rule in included], "excluded": excluded}

    def entry(self, rule: dict) -> str:
        """One rule: its THEN line, then the IF items that are not confirmed, in their order. An item outside an "any"
        group: one "Unconfirmed" line. An "any" group (group id and logic of the split) is written once, where its
        first item is: nothing if one of its items is confirmed (the group holds, as in the resolver); otherwise its
        not_stated items (never a contradicted one), 2 or more under the "any one of" header, a single one as a plain
        "Unconfirmed" line. Check 3: an "all" group with an item starting with "or" is written as an "any" group, always
        under the header (its not_stated items)."""
        lines = [self.template["rule_line"].format(passage_id=rule["passage_id"], then=rule["then"].strip())]
        or_groups = {c["group"] for c in rule["conditions"] if c.get("logic") == "all" and c.get("group")
                     and STARTS_WITH_OR.match(c.get("text") or "")}
        groups = {}
        for c in rule["conditions"]:
            if c.get("logic") == "any" or c.get("group") in or_groups:
                groups.setdefault(c["group"], []).append(c)
        written = set()
        for c in rule["conditions"]:
            if c.get("group") in or_groups:
                if c["group"] not in written:
                    written.add(c["group"])
                    open_items = [m["text"].strip() for m in groups[c["group"]] if m.get("status") == "not_stated"]
                    if open_items:
                        lines.append(self.template["any_header"])
                        lines += [self.template["any_line"].format(condition=text) for text in open_items]
                continue
            if c.get("logic") != "any":
                if c.get("status") != "confirmed":
                    lines.append(self.template["unconfirmed_line"].format(condition=c["text"].strip()))
                continue
            if c["group"] in written:
                continue
            written.add(c["group"])
            members = groups[c["group"]]
            if any(m.get("status") == "confirmed" for m in members):
                continue
            open_items = [m["text"].strip() for m in members if m.get("status") == "not_stated"]
            if len(open_items) == 1:
                lines.append(self.template["unconfirmed_line"].format(condition=open_items[0]))
            elif open_items:
                lines.append(self.template["any_header"])
                lines += [self.template["any_line"].format(condition=text) for text in open_items]
        return "\n".join(lines)


def load_template(path: str) -> dict:
    """prompts/c3b_block_template.json without its comment keys (starting with "_")."""
    data = json.loads(project_path(path).read_text(encoding="utf-8"))
    return {key: value for key, value in data.items() if not key.startswith("_")}


def sha256_of(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()
