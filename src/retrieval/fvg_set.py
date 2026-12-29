"""FV-G, the test set of the combined check (docs/prereg_fvg_combined_18nov.md section 2), loaded WITHOUT any model
call, for the FV-G scripts (scripts/fvg_retrieval.py, fvg_mediation.py, fvg_overapply.py, fvg_rules.py).

Checks before anything is used (a failed check raises ValueError): the frozen prereg, the key and the 30 descriptions
still have the SHA-256 in config.yaml fvg_check (after CRLF -> LF; descriptions with the recipe of
src/retrieval/dense_rag_sets.py), and every item's base file exists.

Cases: the 30 items (FG01-FG30) and the 7 bases (B1-B7, the base processes without any added sentence).
"""

import json
from dataclasses import dataclass, field

from src.config import project_path
from src.retrieval.dense_rag_sets import descriptions_sha256, lf_sha256, targets_of


@dataclass
class FvgSet:
    key: dict                                     # the key, item id -> entry
    items: dict                                   # item id -> description text
    bases: dict                                   # "B1" -> base text
    targets: dict = field(default_factory=dict)   # item id -> accepted target ids (FG01-FG20)
    decoys: dict = field(default_factory=dict)    # item id -> look-alike articles (FG21-FG25)

    def base_of(self, item_id: str) -> str:
        return self.key[item_id]["base"].split(":", 1)[1]

    def cases(self) -> dict:
        """Every case that retrieval runs on: the items, then the bases."""
        return self.items | self.bases


def check_hashes(config: dict, section: str = "fvg_check") -> None:
    spec = config[section]
    for name in ("prereg", "key"):
        if lf_sha256(project_path(spec[name])) != spec[f"{name}_sha256"]:
            raise ValueError(f"{spec[name]} differs from its frozen SHA-256 {spec[f'{name}_sha256']}")


def load_fvg(config: dict, section: str = "fvg_check") -> FvgSet:
    """section "fvg_check" = FV-G; "fvh_check" = FV-H (same layout, the same bases)."""
    spec = config[section]
    check_hashes(config, section)
    key = json.loads(project_path(spec["key"]).read_text(encoding="utf-8"))
    cases_dir, bases_dir = project_path(spec["cases_dir"]), project_path(spec["bases_dir"])
    if descriptions_sha256(cases_dir, key) != spec["descriptions_sha256"]:
        raise ValueError(f"descriptions of FV-G changed: != {spec['descriptions_sha256']}")
    items = {i: (cases_dir / i / "description.txt").read_text(encoding="utf-8") for i in key}
    names = sorted({entry["base"].split(":", 1)[1] for entry in key.values()})
    missing = [b for b in names if not (bases_dir / f"{b}.txt").exists()]
    if missing:
        raise ValueError(f"no base file for {missing} in {bases_dir}")
    bases = {b: (bases_dir / f"{b}.txt").read_text(encoding="utf-8") for b in names}
    return FvgSet(key, items, bases, {i: targets_of(e) for i, e in key.items() if targets_of(e)},
                  {i: list(e["decoy_articles"]) for i, e in key.items() if e.get("decoy_articles")})
