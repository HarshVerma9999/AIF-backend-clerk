"""Check the two sample records in this folder. Needs only Python 3, no installs.

  python3 verify_samples.py

FIX execution report: a real FIX message uses an invisible separator (byte 01)
between fields. The sample file shows it as "|" so people can read it. This
script puts the real separator back, then checks the two numbers every FIX
engine checks: body length (tag 9) and checksum (tag 10).

MT940 statement: checks that opening balance plus the entries equals the
closing balance, which is the first thing a cash reconciliation does.

Both records are made up. The security (EXMP, GB00EXAMPLE2), the firms and the
accounts do not exist.
"""
import os
import re
from decimal import Decimal

HERE = os.path.dirname(os.path.abspath(__file__))


def check_fix(path):
    text = open(path, encoding="ascii").read().strip()
    msg = text.replace("|", "\x01")
    fields = [f.split("=", 1) for f in msg.split("\x01") if f]
    tags = dict(fields)
    # Body length: every byte after the "9=...<SOH>" field, up to and including the SOH before "10=".
    start = msg.index("\x01", msg.index("\x019=") + 1) + 1
    end = msg.rindex("\x0110=") + 1
    body_len = end - start
    checksum = sum(msg[:end].encode("ascii")) % 256
    ok = True
    print("FIX execution report")
    print(f"  fields: {len(fields)}   message type 35={tags['35']} (8 means execution report)")
    for label, got, want in (("body length (tag 9)", body_len, int(tags["9"])),
                             ("checksum (tag 10)", checksum, int(tags["10"]))):
        good = got == want
        ok &= good
        print(f"  {label}: worked out {got}, message says {want} -> {'OK' if good else 'WRONG'}")
    qty, px = Decimal(tags["32"]), Decimal(tags["31"])
    print(f"  the trade: side {tags['54']} (1 means buy), {qty} of {tags['55']} at {px} {tags['15']}, "
          f"trade date {tags['75']}, settles {tags['64']}")
    print(f"  note: {tags['15']} is pence. {qty} x {px} pence = {qty * px / 100} pounds. "
          "Mixing pence and pounds is a classic false break.")
    return ok


def money(s):
    return Decimal(s.replace(",", "."))


def check_mt940(path):
    lines = open(path, encoding="ascii").read().splitlines()
    opening = closing = None
    total = Decimal("0")
    n = 0
    for line in lines:
        if line.startswith(":60F:"):
            m = re.match(r":60F:([CD])(\d{6})([A-Z]{3})([\d,]+)", line)
            opening = money(m.group(4)) * (1 if m.group(1) == "C" else -1)
            ccy = m.group(3)
        elif line.startswith(":62F:"):
            m = re.match(r":62F:([CD])(\d{6})([A-Z]{3})([\d,]+)", line)
            closing = money(m.group(4)) * (1 if m.group(1) == "C" else -1)
        elif line.startswith(":61:"):
            m = re.match(r":61:(\d{6})(\d{4})?(R?[CD])([\d,]+)", line)
            amount = money(m.group(4))
            total += amount if m.group(3).endswith("C") else -amount
            n += 1
    ok = opening + total == closing
    print("MT940 statement")
    print(f"  entries: {n}   currency: {ccy}")
    print(f"  opening {opening} + entries {total} = {opening + total}, statement says {closing} -> {'OK' if ok else 'WRONG'}")
    return ok


if __name__ == "__main__":
    a = check_fix(os.path.join(HERE, "fix44_execution_report.txt"))
    b = check_mt940(os.path.join(HERE, "mt940_client_money_statement.sta"))
    print("ALL OK" if a and b else "SOMETHING IS WRONG")
    raise SystemExit(0 if a and b else 1)
