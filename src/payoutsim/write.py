"""Write one run: ours/, partners/<id>/, bank/, key/ (answer key, kept apart) and manifest.json."""
from __future__ import annotations

import csv
import hashlib
import io
import json
import shutil
from decimal import Decimal
from pathlib import Path

from .config import CONFIG, Config
from .layouts import LAYOUTS, render
from .mt940 import statement_text
from .world import display_name

LEDGER_COLS = ["our_ref", "send_date", "customer_id", "corridor", "partner_id", "aed_amount", "customer_fee_aed",
               "fx_rate", "payout_ccy", "payout_amount", "partner_fee", "payout_due_date", "beneficiary_name",
               "beneficiary_account", "beneficiary_bank"]
KEY_COLS = ["record_id", "source", "kind", "our_ref", "partner_id", "copy", "pair_record_id", "batch_ref",
            "break_type", "break_field", "harmless_diff_types", "split"]
FILE_KEY_COLS = ["file", "kind", "partner_id", "layout_id", "splits"]


def _m(minor) -> str:
    return f"{Decimal(int(minor)) / 100:.2f}"


def _csv(path: Path, header: list[str], rows: list[list]) -> None:
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(header)
    w.writerows(rows)
    path.write_bytes(buf.getvalue().encode("utf-8"))


def write_run(out: Path, cfg: Config, ledger: list[dict], payouts: list[dict], entries: list[dict],
              statements: list[dict], meta: dict) -> dict:
    if out.exists():
        shutil.rmtree(out)
    for sub in ("ours", "partners", "bank", "key"):
        (out / sub).mkdir(parents=True)

    _csv(out / "ours" / "ledger.csv", LEDGER_COLS, [[
        t["our_ref"], t["send_date"].isoformat(), t["customer_id"], t["corridor"], t["partner_id"], _m(t["aed_minor"]),
        _m(t["customer_fee_minor"]), f"{Decimal(t['rate_e6']) / 1_000_000:.6f}", t["payout_ccy"],
        _m(t["payout_minor"]), _m(t["partner_fee_minor"]), t["due_date"].isoformat(), display_name(t["name"]),
        t["account"], t["bank"]] for t in ledger])

    file_rows = [["ours/ledger.csv", "ledger", "", "", ";".join(sorted({t["split"] for t in ledger}))]]
    by_file: dict[tuple, list[dict]] = {}
    for r in payouts:
        by_file.setdefault((r["partner_id"], r["payout_date"]), []).append(r)
    for (pid, d), rows in sorted(by_file.items()):
        lay_id = cfg.partners[pid].layout
        rel = f"partners/{pid}/{pid}_payouts_{d:%Y%m%d}.csv"
        (out / "partners" / pid).mkdir(exist_ok=True)
        (out / rel).write_bytes(render(LAYOUTS[lay_id], sorted(rows, key=lambda r: r["partner_ref"])))
        file_rows.append([rel, "partner_report", pid, lay_id, ";".join(sorted({r["split"] for r in rows}))])
    for s in statements:
        rel = f"bank/{s['partner_id']}_{s['date']:%Y%m%d}.mt940"
        (out / rel).write_bytes(statement_text(s).encode("ascii"))
        file_rows.append([rel, "bank_statement", s["partner_id"], "", ";".join(sorted({e["split"] for e in s["lines"]}))])

    key_rows = [[t["our_ref"], "ours", "transfer", t["our_ref"], t["partner_id"], 1, t["pair_record_id"], "",
                 t["break_type"], t["break_field"], "", t["split"]] for t in ledger]
    key_rows += [[r["partner_ref"], "partner", "payout", r["our_ref"], r["partner_id"], r["copy"], r["our_ref"],
                  r["batch_ref"], r["break_type"], r["break_field"], r["harmless"], r["split"]] for r in payouts]
    key_rows += [[e["record_id"], "bank", e["kind"], "", e["partner_id"], "", "", e["batch_ref"], e["break_type"],
                  e["break_field"], e["harmless"], e["split"]] for e in entries]
    key_rows.sort(key=lambda k: (k[1], k[0]))
    _csv(out / "key" / "answer_key.csv", KEY_COLS, key_rows)
    _csv(out / "key" / "file_key.csv", FILE_KEY_COLS, file_rows)

    files = {str(p.relative_to(out)).replace("\\", "/"): hashlib.sha256(p.read_bytes()).hexdigest()
             for p in sorted(out.rglob("*")) if p.is_file()}
    manifest = dict(meta, config_sha256=hashlib.sha256(CONFIG.read_bytes()).hexdigest(), files=files)
    (out / "manifest.json").write_bytes(json.dumps(manifest, indent=2, default=str).encode("utf-8"))
    return manifest
