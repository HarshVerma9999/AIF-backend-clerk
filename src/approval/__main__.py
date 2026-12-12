"""python3 -m src.approval verify [--db PATH]: prove that no audit-trail row was changed."""
from __future__ import annotations

import argparse
import sys

from src.approval.store import DEFAULT_DB, connect, verify_chain


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python3 -m src.approval")
    sub = ap.add_subparsers(dest="cmd", required=True)
    v = sub.add_parser("verify", help="check that no audit-trail row was changed")
    v.add_argument("--db", default=str(DEFAULT_DB), help="the dashboard's SQLite file")
    args = ap.parse_args(argv)
    ok, bad, n = verify_chain(connect(args.db))
    if ok:
        print(f"Audit trail intact: {n} events checked.")
        return 0
    print(f"Audit trail broken at event #{bad}: that row or the one before it was changed.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
