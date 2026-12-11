"""python -m src.payoutsim.pick_holdouts [--force]

Writes config/payoutsim.local.yaml (git-ignored) with one held-out break type and one held-out partner
layout, picked at random. It prints nothing about the choice: open the file to see it. Do not commit the
file and do not tell the matcher's author the values (CLAUDE.md rule 8)."""
from __future__ import annotations

import secrets
import sys

import yaml

from . import config
from .config import BREAK_TYPES, REPO, load


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    local = config.LOCAL
    if local.exists() and "--force" not in argv:
        sys.exit(f"{local} already exists; left unchanged (use --force to pick again)")
    cfg = load(local=REPO / "config" / "_no_local_file_.yaml")
    layouts = sorted(p.layout for p in cfg.partners.values())
    pick = secrets.SystemRandom()
    choice = {"held_out": {"break_type": pick.choice(BREAK_TYPES), "layouts": [pick.choice(layouts)]}}
    local.write_text("# Picked at random by src.payoutsim.pick_holdouts. Git-ignored: never commit or share.\n"
                     + yaml.safe_dump(choice, sort_keys=False), encoding="utf-8")
    load()                                   # refuse an invalid choice loudly
    print(f"wrote {local} (values not shown; open the file to see them)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
