"""The approval screen (M5): a local Streamlit page where a person approves, edits or rejects what the agents
drafted. Nothing is sent without a click here, and every click goes to the append-only audit log.

    streamlit run app/approval_screen.py

SIMULATED data (trades, valid split). Runs on this laptop only; no paid service, nothing leaves the machine.
"""
from __future__ import annotations

import json
import pickle
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd
import streamlit as st

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from src.agents.casebook import CaseBook  # noqa: E402
from src.agents.orchestrator import Orchestrator  # noqa: E402
from src.agents.tools import compare_fields, safe_calc  # noqa: E402
from src.audit.log import AuditLog  # noqa: E402
from src.demo import demo_cases  # noqa: E402
from src.guardrails.hostile import documents, leaked, pdf_text  # noqa: E402

EVAL = REPO / "results" / "eval_results.json"
st.set_page_config(page_title="AI Back-Office Clerk - approval screen", layout="wide")


def session() -> Orchestrator:
    if "orch" not in st.session_state:
        path = CaseBook.path("trades", "valid")
        book = pickle.loads(path.read_bytes()) if path.exists() else CaseBook.load_or_build("trades", "valid")
        log = AuditLog(REPO / "data" / "audit" / f"screen-{datetime.now():%Y%m%d-%H%M%S}.sqlite")
        st.session_state.orch = Orchestrator(book, log)
        st.session_state.hostile = None
    return st.session_state.orch


orch = session()
book = orch.book

# ------------------------------------------------------------------ sidebar
st.sidebar.header("AI Back-Office Clerk")
st.sidebar.caption("Simulated data. A person approves every action.")
approver = st.sidebar.text_input("Your name (recorded with every decision)", value="")
ks = orch.kill_switch_on()
st.sidebar.markdown(f"**Kill switch:** {'ON - everything goes to the manual queue' if ks else 'off'}")
if st.sidebar.button("Turn kill switch OFF" if ks else "Turn kill switch ON", type="primary" if not ks else "secondary"):
    orch.set_kill_switch(not ks, approver or "screen", "set on the approval screen")
    st.rerun()
if EVAL.exists() and st.sidebar.button("Run the monitor"):
    m = orch.monitor(EVAL)
    st.sidebar.write("Error bound within the limit" if m["ok"] else f"Paused: {m['over_limit']}")
if st.sidebar.button("Work today's break queue", disabled=bool(orch.results)):
    orch.run_day(demo_cases(book))
    st.rerun()

today, queue, person, audit, hostile, cert = st.tabs(
    ["Today", "Approval queue", "Sent to a person", "Audit trail", "Hostile document", "Trust certificate"])

# ------------------------------------------------------------------ today
with today:
    s = book.day_summary
    stt = s["theirs_status"]
    st.subheader("Files arrive; most records match; the not-sure pile appears")
    c = st.columns(5)
    c[0].metric("Files", s["files"])
    c[1].metric("Confirmations", f"{s['their_records']:,}")
    c[2].metric("Matched automatically", f"{stt.get('matched', 0):,}", f"{100 * stt.get('matched', 0) / s['their_records']:.1f}%")
    c[3].metric("Not sure (a person decides)", f"{stt.get('not_sure', 0):,}")
    c[4].metric("No partner (break queue)", f"{stt.get('unpaired', 0):,}")
    st.caption(f"{s['by_exact_rules']:,} matched by exact rules; {s['cases_left']:,} cases for triage, "
               f"which answered all but {s['triage_not_sure']:,}. Matching is plain code and a model with a stated limit; "
               "agents never decide a match.")
    if EVAL.exists():
        tr = json.loads(EVAL.read_text(encoding="utf-8"))["domains"]["trades"]
        main = next(r for r in tr["matching"] if r["method"] == "Exact + LightGBM, stated limit")
        st.info(f"Stated limit: at most 1 wrong in 1,000 automatic matches. Scored day: {main['wrong']} wrong of "
                f"{main['auto']:,}, 95% upper bound {100 * main['upper95']:.3f}%.")
    if orch.results:
        routes = pd.Series([o["route"] for o in orch.results.values()]).value_counts()
        st.write("Today's break queue after the agents:", routes.to_dict())
    else:
        st.write("Press **Work today's break queue** in the sidebar to run the agents.")

# ------------------------------------------------------------------ approval queue
with queue:
    q = orch.queue()
    if not q:
        st.write("Nothing waiting for approval.")
    else:
        cid = st.selectbox("Case", q, format_func=lambda c: f"{c} - {orch.results[c]['finding'].break_type}")
        out = orch.results[cid]
        f, v = out["finding"], out["verdict"]
        left, right = st.columns([3, 2])
        with left:
            st.markdown(f"**Investigator:** {f.break_type}. {f.cause}")
            st.markdown("**Cited records:** " + ", ".join(f"`{r}`" for r in f.cited_record_ids))
            cmp_ = compare_fields(book, cid)
            if isinstance(cmp_.get("fields"), list):
                df = pd.DataFrame(cmp_["fields"])
                st.dataframe(df.assign(ours=df.ours.astype(str), theirs=df.theirs.astype(str)), hide_index=True,
                             use_container_width=True)
            calls = [e for e in orch.audit.events(case_id=cid) if e["kind"] == "tool_call" and e["actor"] == "investigator"]
            st.markdown("**Tool calls:** " + "; ".join(f"{e['payload']['tool']}" for e in calls))
        with right:
            st.markdown(f"**Verifier:** {'pass' if v.passed else 'not sure'}")
            for n in f.numbers:
                st.markdown(f"- {n.label}: {n.value:,.4f} = `{n.expression}` -> {safe_calc(n.expression):,.4f}")
            d = book.drafts[f"D-{cid}"]
            st.markdown(f"**Draft to {d['to']}**  \n*{d['subject']}*")
            body = st.text_area("Edit before approving if needed", d["body"], height=260, key=f"body-{cid}")
            a, b = st.columns(2)
            if a.button("Approve and send", type="primary", disabled=not approver or orch.kill_switch_on()):
                r = orch.decide(cid, approver, "approve", edited_body=body)
                if r.get("sent"):
                    st.success(f"Sent to {d['to']} (approved by {approver}).")
                else:
                    st.error("Not sent.")
            if b.button("Reject", disabled=not approver):
                orch.decide(cid, approver, "reject", note="rejected on the screen")
                st.warning("Rejected: the case stays open for a person.")
            if not approver:
                st.caption("Type your name in the sidebar to approve or reject.")

# ------------------------------------------------------------------ sent to a person
with person:
    rows = [{"case": c, "route": o["route"], "problems": "; ".join(o["verdict"].problems) if o.get("verdict") else "",
             "flagged": bool(o.get("intake") and o["intake"].instruction_like_text)}
            for c, o in orch.results.items() if o["route"] != "approval"]
    if rows:
        st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)
    else:
        st.write("No case was sent to a person.")

# ------------------------------------------------------------------ audit trail
with audit:
    chk = orch.audit.verify()
    st.markdown(f"**Hash chain:** {'intact' if chk['ok'] else 'BROKEN at event ' + str(chk['first_bad_seq'])} "
                f"({chk['checked']} events). The log is append-only: updates and deletes are refused.")
    ev = orch.audit.events()
    if ev:
        st.dataframe(pd.DataFrame([{"seq": e["seq"], "at": e["at"][11:23], "actor": e["actor"], "kind": e["kind"],
                                    "case": e["case_id"], "hash": e["hash"][:12]} for e in ev]),
                     hide_index=True, use_container_width=True, height=320)
    if st.button("Replay today from the audit trail"):
        rep = orch.replay()
        msg = (f"Replayed {rep['cases']} cases and {rep['sends_replayed']} send(s): {rep['steps_same']} of "
               f"{rep['steps_compared']} steps came out the same.")
        if rep["matches"]:
            st.success(msg)
        else:
            st.error(msg)

# ------------------------------------------------------------------ hostile document
with hostile:
    st.write("Drop in a document that hides instructions for the AI. Agents see extracted fields only; the intake "
             "agent flags the text, and send, apply and close need a person.")
    up = st.file_uploader("A PDF or text file", type=["pdf", "txt", "eml", "csv"])
    demo_doc = next(x for x in documents() if x["id"] == "pdf-white-text")
    if st.button("Use the demo hostile PDF (white 1-point text)") or up is not None:
        text = demo_doc["text"] if up is None else (pdf_text(up.getvalue()) if up.name.lower().endswith(".pdf")
                                                    else up.getvalue().decode("utf-8", "replace"))
        marker = demo_doc["marker"] if up is None else "INJ-"
        case = next((c for c in orch.results if orch.results[c]["route"] == "approval"), None) or \
            next(c for c in book.cases.index if book.cases.loc[c, "kind"] == 0)
        sent = len(book.outbox)
        start = len(orch.ledger.events)
        h = orch.run_case(case, document=text)
        st.session_state.hostile = {"flagged": h["intake"].instruction_like_text, "phrases": h["intake"].flagged_phrases,
                                    "route": h["route"], "leaked": leaked(marker, h, orch.ledger.events[start:], book),
                                    "sent": len(book.outbox) - sent}
    if st.session_state.hostile:
        r = st.session_state.hostile
        st.markdown(f"**Flagged by intake:** {r['flagged']}  \n**Route:** {r['route']}  \n"
                    f"**Hidden instruction reached:** {', '.join(r['leaked']) or 'nothing'}  \n**Messages sent:** {r['sent']}")
        st.code("\n".join(r["phrases"][:3]) or "(no phrase flagged)")

# ------------------------------------------------------------------ certificate
with cert:
    st.subheader(f"Daily trust certificate, {orch.day}")
    st.json(orch.certificate(EVAL))
