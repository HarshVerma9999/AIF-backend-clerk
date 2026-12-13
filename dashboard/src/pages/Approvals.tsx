import { useCallback, useEffect, useState } from "react";
import { Bot, CheckCheck, Inbox, ShieldAlert } from "lucide-react";
import { api2, ApiError, type DeskDraft, type DeskView } from "@/lib/api";
import { useClerk } from "@/components/clerk";
import { Card } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { EmptyState, PageHeader } from "@/components/ui/page-header";

function DraftCard({ d, onDone }: { d: DeskDraft; onDone: () => void }) {
  const [clerk] = useClerk();
  const [body, setBody] = useState(d.body);
  const [rejecting, setRejecting] = useState(false);
  const [reason, setReason] = useState("");
  const [msg, setMsg] = useState("");
  const [busy, setBusy] = useState(false);
  const edited = body !== d.body;
  async function run(fn: () => Promise<unknown>) {
    setBusy(true); setMsg("");
    try { await fn(); onDone(); } catch (e) { setMsg(e instanceof ApiError ? e.message : "Couldn't save. Try again."); } finally { setBusy(false); }
  }
  return (
    <Card className="p-5">
      <div className="flex flex-wrap items-center gap-2">
        <span className="font-mono text-sm font-semibold">{d.case_id}</span>
        {d.finding.break_type && <Badge variant="warning">{d.finding.break_type}</Badge>}
        <Badge variant={d.verifier.passed ? "positive" : "danger"}>{d.verifier.passed ? "Verifier passed" : "Verifier found problems"}</Badge>
        <span className="ml-auto font-mono text-[11px] text-muted-foreground">sha256 {d.sha256.slice(0, 10)}</span>
      </div>
      {d.finding.cause && <p className="mt-2 text-sm text-muted-foreground">{d.finding.cause}{d.finding.confidence != null && <span className="ml-1 font-mono text-xs">(confidence {d.finding.confidence})</span>}</p>}
      {d.verifier.problems.length > 0 && <ul className="mt-1 list-disc pl-5 text-xs text-danger">{d.verifier.problems.map((p, i) => <li key={i}>{p}</li>)}</ul>}
      <div className="mt-3 rounded-lg border border-border">
        <div className="border-b border-border px-3 py-2 text-xs text-muted-foreground">To <span className="text-foreground">{d.to}</span> · {d.subject}</div>
        <textarea value={body} onChange={(e) => { setBody(e.target.value); setMsg(""); }} rows={6} aria-label="Draft message"
          className="w-full resize-y bg-transparent p-3 font-mono text-[13px] leading-relaxed focus-visible:outline-none" />
      </div>
      <p className="mt-1 text-xs text-muted-foreground">Evidence: {d.evidence_ids.join(", ") || "none"}{edited && " · edited: a new draft and a new hash will be sent"}</p>
      <div className="mt-3 space-y-2">
        {rejecting && (
          <label className="block text-sm"><span className="text-muted-foreground">Why reject it?</span>
            <input value={reason} onChange={(e) => { setReason(e.target.value); setMsg(""); }} placeholder="The cause is wrong; it's a time-zone difference"
              className="mt-1 flex h-10 w-full rounded-lg border border-input bg-background px-3 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring" /></label>
        )}
        <div className="flex flex-wrap items-center gap-2">
          {!rejecting ? (<>
            <Button disabled={busy} onClick={() => run(() => api2.approve(d.case_id, clerk, edited ? body : undefined))}>Approve and send as {clerk}</Button>
            <Button variant="secondary" disabled={busy} onClick={() => setRejecting(true)}>Reject</Button>
          </>) : (<>
            <Button variant="danger" disabled={busy} onClick={() => { if (!reason.trim()) { setMsg("Give a reason for rejecting the draft."); return; } run(() => api2.reject(d.case_id, clerk, reason)); }}>Reject draft</Button>
            <Button variant="ghost" onClick={() => { setRejecting(false); setReason(""); setMsg(""); }}>Cancel</Button>
          </>)}
          <p role="status" className="text-sm text-danger">{msg}</p>
        </div>
      </div>
    </Card>
  );
}

const KIND: Record<string, string> = { approved: "Approved", rejected: "Rejected", draft_edited: "Draft edited", sent: "Sent (stub)" };

export default function Approvals() {
  const [view, setView] = useState<DeskView | null>(null);
  const [err, setErr] = useState("");
  const [loading, setLoading] = useState(true);
  const load = useCallback(() => {
    setErr(""); setLoading(true);
    api2.desk().then(setView).catch((e) => setErr(e instanceof ApiError ? e.message : String(e))).finally(() => setLoading(false));
  }, []);
  useEffect(() => { load(); }, [load]);
  return (
    <div className="space-y-5">
      <PageHeader title="Approvals" description="The approval gate from pull request #14. The orchestrator is the only part that can send, and only after a named person approves the exact draft." />
      <Card className="flex items-start gap-3 border-warning/30 bg-warning/5 p-4 text-sm">
        <Bot className="mt-0.5 h-5 w-5 text-warning" />
        <p>Drafts come from the agent pipeline with <strong>rule-based stand-ins, no model</strong>, on #14's simulated trade cases. Approving runs #14's send stub: the message goes to an in-memory outbox and the audit trail. Nothing leaves the laptop.</p>
      </Card>
      {view?.summary.kill_switch && <Card className="flex items-center gap-3 border-danger/30 bg-danger/5 p-4 text-sm text-danger"><ShieldAlert className="h-5 w-5" />The kill switch is on: nothing can be approved or sent.</Card>}
      {err && <Card className="border-danger/30 bg-danger/5 p-4 text-sm text-danger">{err}</Card>}
      {loading && !view && <p className="text-sm text-muted-foreground">Running today's cases through the agent pipeline… the first load can take a minute.</p>}
      {view && (<>
        <div className="flex flex-wrap gap-2 text-xs text-muted-foreground">
          {Object.entries(view.summary.routes ?? {}).map(([r, n]) => <Badge key={r} variant="outline">{r}: {n}</Badge>)}
          <Badge variant="outline">sent: {view.summary.sent ?? 0}</Badge>
        </div>
        {view.pending.length ? <div className="grid gap-4 xl:grid-cols-2">{view.pending.map((d) => <DraftCard key={d.case_id} d={d} onDone={load} />)}</div>
          : <EmptyState icon={Inbox} title="Nothing waiting for approval" description="Every draft from today's cases has been approved or rejected." />}
        <Card className="p-5">
          <h3 className="mb-2 text-sm font-semibold"><CheckCheck className="mr-1 inline h-4 w-4" />Decided today</h3>
          {view.decided.length ? (
            <table className="w-full text-left text-sm">
              <thead className="text-xs text-muted-foreground"><tr><th className="pb-2 font-medium">Time</th><th className="pb-2 font-medium">Case</th><th className="pb-2 font-medium">What</th><th className="pb-2 font-medium">Who</th><th className="pb-2 font-medium">Note</th></tr></thead>
              <tbody>{view.decided.map((e) => (
                <tr key={e.seq} className="border-t border-border/60"><td className="py-2 font-mono text-xs">{e.at.slice(11, 19)}</td><td className="py-2 font-mono text-xs">{e.case_id}</td><td className="py-2">{KIND[e.kind] ?? e.kind}{e.to && ` to ${e.to}`}</td><td className="py-2">{e.actor}</td><td className="py-2 text-muted-foreground">{e.note}</td></tr>))}</tbody>
            </table>
          ) : <p className="text-sm text-muted-foreground">No decisions yet.</p>}
        </Card>
      </>)}
    </div>
  );
}
