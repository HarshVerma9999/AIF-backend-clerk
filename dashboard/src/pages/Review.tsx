import { useCallback, useEffect, useMemo, useState, type KeyboardEvent as ReactKeyboardEvent, type ReactNode } from "react";
import { AlertTriangle, ArrowLeftRight, Check, CircleCheck, Inbox, StickyNote } from "lucide-react";
import { api, ApiError, BREAK_TYPES, DEMO, VERDICTS, type CaseDetail, type CaseRow, type CaseStatus, type FeedbackRow, type Verdict } from "@/lib/api";
import { useClerk } from "@/components/clerk";
import { Card } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { EmptyState, PageHeader } from "@/components/ui/page-header";
import { cn } from "@/lib/utils";

type Tab = CaseStatus | "done";
const TABS: { id: Tab; label: string }[] = [
  { id: "not_sure", label: "Not sure" },
  { id: "unpaired", label: "Not matched" },
  { id: "done", label: "Done today" },
];
const today = () => new Date().toISOString().slice(0, 10);
const shortId = (cid: string) => cid.split("/").slice(2).join("/");
const verdictLabel = (v: string) => VERDICTS.find((x) => x.code === v)?.label ?? v;

function Kbd({ children }: { children: ReactNode }) {
  return <span className="rounded border border-border bg-muted px-1 font-mono text-[11px] text-muted-foreground">{children}</span>;
}

export default function Review() {
  const [clerk] = useClerk();
  const [tab, setTab] = useState<Tab>("not_sure");
  const [cases, setCases] = useState<CaseRow[]>([]);
  const [doneRows, setDoneRows] = useState<FeedbackRow[]>([]);
  const [decided, setDecided] = useState<Record<string, string>>({});
  const [selected, setSelected] = useState<string | null>(null);
  const [detail, setDetail] = useState<CaseDetail | null>(null);
  const [loadError, setLoadError] = useState("");
  const [verdict, setVerdict] = useState<Verdict | null>(null);
  const [breakType, setBreakType] = useState("");
  const [partner, setPartner] = useState("");
  const [note, setNote] = useState("");
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);
  const [saving, setSaving] = useState(false);

  const load = useCallback(async () => {
    setLoadError("");
    try {
      if (tab === "done") {
        const rows = await api.feedback();
        setDoneRows(rows.filter((r) => r.time.startsWith(today())).reverse());
      } else {
        const rows = await api.cases(tab);
        setCases(rows);
        setSelected((cur) => (cur && rows.some((r) => r.case_id === cur) ? cur : rows[0]?.case_id ?? null));
      }
    } catch (e) {
      setLoadError(e instanceof ApiError ? e.message : String(e));
    }
  }, [tab]);
  useEffect(() => { load(); }, [load]);

  useEffect(() => {
    setVerdict(null); setBreakType(""); setPartner(""); setNote(""); setDetail(null);
    if (!selected) return;
    api.caseDetail(selected).then(setDetail).catch((e) => setLoadError(e instanceof ApiError ? e.message : String(e)));
  }, [selected]);

  const open = useMemo(() => cases.filter((c) => !decided[c.case_id]), [cases, decided]);
  const move = useCallback((step: number) => {
    if (!cases.length) return;
    const i = Math.max(0, cases.findIndex((c) => c.case_id === selected));
    setSelected(cases[(i + step + cases.length) % cases.length].case_id);
  }, [cases, selected]);

  const pick = (v: Verdict) => { setVerdict(v); setMsg(null); };

  async function save() {
    if (!detail) return;
    if (!verdict) { setMsg({ ok: false, text: "Pick a verdict first." }); return; }
    if (verdict === "real_break" && !breakType) { setMsg({ ok: false, text: "Choose the break type first." }); return; }
    if (verdict === "partner_is_other_record" && !partner) { setMsg({ ok: false, text: "Pick the record that is the partner." }); return; }
    let ours_id = detail.ours?.record_id ?? "";
    let theirs_id = detail.theirs?.record_id ?? "";
    if (verdict === "partner_is_other_record") { if (detail.source === "theirs") ours_id = partner; else theirs_id = partner; }
    setSaving(true);
    try {
      const row = await api.saveFeedback({ case_id: detail.case_id, ours_id, theirs_id, verdict, note,
        break_type: verdict === "real_break" ? breakType : "", clerk });
      setDecided((d) => ({ ...d, [detail.case_id]: verdictLabel(row.verdict) }));
      setMsg({ ok: true, text: `${DEMO ? "Kept in this browser only (demo)" : "Saved to feedback"}: ${shortId(row.case_id)}, “${verdictLabel(row.verdict)}” · ${row.time.slice(11, 16)} UTC · model ${row.model_version}` });
      const next = open.find((c) => c.case_id !== detail.case_id);
      if (next) setTimeout(() => setSelected(next.case_id), 900);
    } catch (e) {
      setMsg({ ok: false, text: e instanceof ApiError ? e.message : "Couldn't save. Try again." });
    } finally {
      setSaving(false);
    }
  }

  useEffect(() => {
    function onKey(e: KeyboardEvent) {
      const t = e.target as HTMLElement;
      if (t.tagName === "TEXTAREA" || t.tagName === "SELECT" || t.tagName === "INPUT") return;
      if (e.key === "j") { move(1); e.preventDefault(); }
      if (e.key === "k") { move(-1); e.preventDefault(); }
      const n = Number(e.key);
      if (n >= 1 && n <= 6) { pick(VERDICTS[n - 1].code); e.preventDefault(); }
      if (e.key === "Escape") { setVerdict(null); setMsg(null); }
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [move]);

  const onNoteKey = (e: ReactKeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); save(); }
  };

  return (
    <div className="space-y-5">
      <PageHeader title="Review queue" description="Cases the system would not decide by itself. Your verdict and note go into the feedback table." />
      <div className="flex gap-5 border-b border-border">
        {TABS.map((t) => (
          <button key={t.id} onClick={() => setTab(t.id)}
            className={cn("-mb-px border-b-2 px-1 pb-2 text-sm", tab === t.id ? "border-foreground font-medium text-foreground" : "border-transparent text-muted-foreground hover:text-foreground")}>
            {t.label}{t.id !== "done" && tab === t.id && <span className="ml-1.5 font-mono text-xs text-muted-foreground">{open.length}</span>}
          </button>
        ))}
      </div>

      {loadError && <Card className="border-danger/30 bg-danger/5 p-4 text-sm text-danger"><p>{loadError}</p><Button size="sm" variant="secondary" className="mt-2" onClick={load}>Retry</Button></Card>}

      {tab === "done" ? (
        doneRows.length ? (
          <Card className="overflow-hidden">
            <table className="w-full text-left text-sm">
              <thead className="text-xs text-muted-foreground"><tr><th className="p-3 font-medium">Case</th><th className="p-3 font-medium">Verdict</th><th className="p-3 font-medium">Note</th><th className="p-3 font-medium">Time (UTC)</th></tr></thead>
              <tbody>{doneRows.map((r, i) => (
                <tr key={i} className="border-t border-border/60"><td className="p-3 font-mono text-xs">{shortId(r.case_id)}</td><td className="p-3">{verdictLabel(r.verdict)}{r.break_type && ` · ${r.break_type}`}</td><td className="p-3 text-muted-foreground">{r.note}</td><td className="p-3 font-mono text-xs">{r.time.slice(11)}</td></tr>
              ))}</tbody>
            </table>
          </Card>
        ) : <EmptyState icon={Inbox} title="No verdicts yet today" description="Verdicts you save appear here." />
      ) : !cases.length && !loadError ? (
        <EmptyState icon={CircleCheck} title="Nothing waiting" description="No case in this tab for this run." />
      ) : (
        <div className="grid gap-4 lg:grid-cols-[300px_minmax(0,1fr)]">
          <Card className="max-h-[75vh] overflow-y-auto">
            <div className="flex items-center justify-between p-3 text-xs text-muted-foreground"><span>Lowest score first</span><span><Kbd>J</Kbd> <Kbd>K</Kbd></span></div>
            {cases.map((c) => (
              <button key={c.case_id} onClick={() => setSelected(c.case_id)}
                className={cn("block w-full border-t border-border/60 p-3 text-left", c.case_id === selected ? "bg-accent/10" : "hover:bg-muted/60")}>
                <div className="flex items-center gap-2"><span className="font-mono text-xs font-medium">{c.record_id}</span><span className="flex-1" />
                  {decided[c.case_id] ? <Badge variant="positive"><Check className="h-3 w-3" />{decided[c.case_id]}</Badge> : <span className="font-mono text-xs text-muted-foreground">{c.score ?? "–"}</span>}</div>
                <div className="mt-0.5 text-xs text-muted-foreground">{c.reason} · {c.broker}</div>
                {c.first_difference && <div className="mt-1 text-xs text-warning"><AlertTriangle className="mr-1 inline h-3 w-3" />{c.first_difference}</div>}
              </button>
            ))}
          </Card>

          <Card className="p-5">
            {!detail ? <p className="text-sm text-muted-foreground">Loading case…</p> : (
              <div className="space-y-4">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-mono text-base font-semibold">{shortId(detail.case_id)}</span>
                  <Badge variant={detail.status === "not_sure" ? "warning" : "danger"}>{detail.status === "not_sure" ? "Not sure" : "Not matched"}</Badge>
                  <span className="text-sm text-muted-foreground">{detail.reason}</span><span className="flex-1" />
                  <span className="font-mono text-xs text-muted-foreground">score {detail.score ?? "–"} · {detail.broker}</span>
                </div>

                <table className="w-full table-fixed text-left text-sm">
                  <thead className="text-xs text-muted-foreground"><tr><th className="w-[28%] pb-2 font-medium">Field</th><th className="pb-2 font-medium">Our booking</th><th className="pb-2 font-medium">Broker confirmation</th></tr></thead>
                  <tbody>
                    {detail.fields.length ? detail.fields.map((f) => (
                      <tr key={f.field} className="border-t border-border/60 align-top">
                        <td className="py-1.5 text-muted-foreground">{f.label}</td>
                        <td className="py-1.5 font-mono text-[13px]">{f.ours || "–"}</td>
                        <td className={cn("py-1.5 font-mono text-[13px]", f.differs && "font-semibold text-warning")}>
                          {f.differs && <AlertTriangle className="mr-1 inline h-3.5 w-3.5" aria-label="differs" />}{f.theirs || "–"}
                          {f.differs && <div className="font-sans text-xs font-normal text-warning/90">{f.why}</div>}
                        </td>
                      </tr>
                    )) : (
                      <tr className="border-t border-border/60"><td colSpan={3} className="py-3 text-sm text-muted-foreground">No candidate partner was found for this record.</td></tr>
                    )}
                  </tbody>
                </table>

                {detail.rivals.length > 0 && (
                  <div className="rounded-lg bg-muted/60 p-3 text-sm"><ArrowLeftRight className="mr-1.5 inline h-4 w-4 text-muted-foreground" />Other possible partners:{" "}
                    {detail.rivals.map((r) => <span key={r.record_id} className="ml-2 font-mono text-xs">{r.record_id} <span className="text-muted-foreground">({r.score})</span></span>)}</div>
                )}
                {detail.notes.length > 0 && (
                  <div className="rounded-lg border border-dashed border-border p-3 text-sm"><div className="mb-1 text-xs text-muted-foreground"><StickyNote className="mr-1 inline h-3.5 w-3.5" />Earlier notes on this broker's cases</div>
                    {detail.notes.map((n, i) => <p key={i}>“{n.note}” <span className="text-xs text-muted-foreground">{n.clerk} · {n.time.slice(0, 10)}</span></p>)}</div>
                )}
                {detail.history.length > 0 && <p className="text-xs text-muted-foreground">Already decided: {detail.history.map((h) => `${verdictLabel(h.verdict)} by ${h.clerk}`).join("; ")}</p>}

                <div>
                  <p className="mb-2 text-sm text-muted-foreground">Your verdict</p>
                  <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                    {VERDICTS.map((v, i) => (
                      <button key={v.code} onClick={() => pick(v.code)} aria-pressed={verdict === v.code}
                        className={cn("flex items-center gap-2 rounded-lg border px-3 py-2 text-left text-sm", verdict === v.code ? "border-foreground bg-foreground text-background" : "border-border bg-card hover:bg-muted")}>
                        <Kbd>{i + 1}</Kbd>{v.label}
                      </button>
                    ))}
                  </div>
                </div>
                {verdict === "real_break" && (
                  <label className="block text-sm"><span className="text-muted-foreground">Break type</span>
                    <select value={breakType} onChange={(e) => { setBreakType(e.target.value); setMsg(null); }} className="mt-1 h-10 w-full rounded-lg border border-input bg-background px-3 text-sm">
                      <option value="">Choose the break type</option>{BREAK_TYPES.map((b) => <option key={b}>{b}</option>)}
                    </select></label>
                )}
                {verdict === "partner_is_other_record" && (
                  <label className="block text-sm"><span className="text-muted-foreground">The record that is the partner</span>
                    <select value={partner} onChange={(e) => { setPartner(e.target.value); setMsg(null); }} className="mt-1 h-10 w-full rounded-lg border border-input bg-background px-3 text-sm">
                      <option value="">Choose a record</option>{detail.rivals.map((r) => <option key={r.record_id} value={r.record_id}>{r.record_id} (score {r.score})</option>)}
                    </select></label>
                )}
                <label className="block text-sm"><span className="text-muted-foreground">Note for the next clerk. Enter saves the verdict and the note.</span>
                  <textarea value={note} onChange={(e) => setNote(e.target.value)} onKeyDown={onNoteKey} rows={2} placeholder="Same fill; broker prints time to the minute"
                    className="mt-1 w-full resize-none rounded-lg border border-input bg-background p-2.5 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring" /></label>
                <div className="flex items-center gap-3">
                  <Button onClick={save} disabled={saving}>{saving ? "Saving…" : "Save verdict"}</Button>
                  <p role="status" className={cn("text-sm", msg?.ok ? "text-positive" : "text-danger")}>{msg?.text}</p>
                </div>
              </div>
            )}
          </Card>
        </div>
      )}
    </div>
  );
}
