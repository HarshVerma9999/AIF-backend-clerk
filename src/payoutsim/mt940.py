"""Write one MT940 customer statement (the text block fields, CRLF line ends, as bank exports give them).

  :20:   statement reference          :25:  account (BIC/number)     :28C: statement number/sequence
  :60F:  opening balance (C/D, date YYMMDD, currency, amount with a decimal comma)
  :61:   one entry: value date YYMMDD, booking date MMDD, C/D, amount, NTRF, our reference//bank reference
  :86:   details of the entry
  :62F:  closing balance              :64:  closing available balance                 -  end of statement
"""
from __future__ import annotations


def amount(minor: int) -> str:
    return f"{abs(minor) // 100},{abs(minor) % 100:02d}"


def _balance(tag: str, minor: int, d, ccy: str) -> str:
    return f":{tag}:{'C' if minor >= 0 else 'D'}{d:%y%m%d}{ccy}{amount(minor)}"


def statement_text(s: dict) -> str:
    lines = [f":20:S{s['partner_id']}{s['date']:%y%m%d}", f":25:{s['account']}", f":28C:{s['number']:05d}/001",
             _balance("60F", s["opening"], s["prev_date"], s["ccy"])]
    for e in s["lines"]:
        dc = "C" if e["amount"] >= 0 else "D"
        lines.append(f":61:{e['value_date']:%y%m%d}{e['booking_date']:%m%d}{dc}{amount(e['amount'])}"
                     f"NTRF{e['record_id']}//{e['bank_ref']}")
        lines.append(f":86:{e['narrative']}")
    lines += [_balance("62F", s["closing"], s["date"], s["ccy"]), _balance("64", s["closing"], s["date"], s["ccy"]), "-"]
    return "\r\n".join(lines) + "\r\n"
