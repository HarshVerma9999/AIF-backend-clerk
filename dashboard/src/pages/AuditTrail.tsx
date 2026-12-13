import { useCallback, useEffect, useState } from "react";
import { Link2, ShieldAlert, ShieldCheck } from "lucide-react";
import { api2, ApiError, type AuditEvent, type VerifyResult } from "@/lib/api";
import { Card } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { EmptyState, PageHeader } from "@/components/ui/page-header";

const KIND: Record<string, string> = {
  verdict_saved: "Clerk verdict saved", audit_check: "Audit check", case_opened: "Case opened", tool_call: "Tool call",
  intake: "Intake form", finding: "Finding", verdict: "Verifier verdict", draft: "Draft", routed: "Routed",
  approved: "Approved", rejected: "Rejected", draft_edited: "Draft edited", sent: "Sent (stub)",
  kill_switch: "Kill switch", monitor_check: "Monitor check",
};
function summary(e: AuditEvent): string {
  const p = e.payload as Record<string, unknown>;
  const s = (v: unknown) => (typeof v === "object" ? JSON.stringify(v) : String(v));
  if (e.kind === "verdict_saved") return `${p.verdict}${p.break_type ? ` · ${p.break_type}` : ""}${p.has_note ? " · with note" : ""}`;
  if (e.kind === "tool_call") return `${p.tool}${p.ok === false ? " · refused" : ""}${p.unsafe ? " · unsafe" : ""}`;
  if (e.kind === "routed") return s(p.route);
  if (e.kind === "case_opened") return `document ${s(p.document_sha256).slice(0, 10)}`;
  if (["approved", "rejected", "sent", "draft_edited"].includes(e.kind)) return [p.draft_id, p.to, p.note].filter(Boolean).map(s).join(" · ");
  if (p.sha256) return `form ${s(p.sha256).slice(0, 10)}`;
  return Object.entries(p).slice(0, 3).map(([k, v]) => `${k} ${s(v)}`).join(" · ");
}

export default function AuditTrail() {
  const [events, setEvents] = useState<AuditEvent[]>([]);
  const [v, setV] = useState<VerifyResult | null>(null);
  const [err, setErr] = useState("");
  const load = useCallback(() => {
    setErr("");
    api2.auditTrail().then(setEvents).catch((e) => setErr(e instanceof ApiError ? e.message : String(e)));
    api2.verify().then(setV).catch(() => setV(null));
  }, []);
  useEffect(() => { load(); }, [load]);
  return (
    <div className="space-y-5">
      <PageHeader title="Audit trail" description="Every clerk verdict, agent step and approval, in order, from the audit log of pull request #14. Each row carries the hash of the row before it, so a changed row breaks the chain from there on.">
        <Button variant="secondary" onClick={load}>Verify chain</Button>
      </PageHeader>
      {v && (
        <Card className={v.ok ? "flex items-center gap-3 border-positive/30 bg-positive/5 p-4" : "flex items-center gap-3 border-danger/30 bg-danger/5 p-4"}>
          {v.ok ? <ShieldCheck className="h-5 w-5 text-positive" /> : <ShieldAlert className="h-5 w-5 text-danger" />}
          <p className="text-sm">{v.ok ? `Chain intact: ${v.checked} events checked.` : `Chain broken at event #${v.first_bad}: that row or the one before it was changed.`}
            <span className="ml-2 font-mono text-xs text-muted-foreground">same check as python3 -m src.approval verify</span></p>
        </Card>
      )}
      {err && <Card className="border-danger/30 bg-danger/5 p-4 text-sm text-danger">{err}</Card>}
      {events.length ? (
        <Card className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="text-xs text-muted-foreground"><tr><th className="p-3 font-medium">#</th><th className="p-3 font-medium">Time</th><th className="p-3 font-medium">Who</th><th className="p-3 font-medium">What</th><th className="p-3 font-medium">Case</th><th className="p-3 font-medium">Detail</th><th className="p-3 font-medium">Hash</th><th className="p-3 font-medium">Previous</th></tr></thead>
            <tbody>{events.map((e) => (
              <tr key={e.seq} className="border-t border-border/60 align-top">
                <td className="p-3 font-mono text-xs">{e.seq}</td><td className="p-3 font-mono text-xs">{e.at.replace("T", " ").slice(0, 19)}</td><td className="p-3">{e.actor}</td>
                <td className="p-3">{KIND[e.kind] ?? e.kind}</td><td className="p-3 font-mono text-xs">{e.case_id.includes("/") ? e.case_id.split("/").slice(2).join("/") : e.case_id}</td>
                <td className="max-w-[320px] truncate p-3 text-muted-foreground" title={summary(e)}>{summary(e)}</td>
                <td className="p-3 font-mono text-xs">{e.hash.slice(0, 10)}</td><td className="p-3 font-mono text-xs text-muted-foreground">{e.prev_hash.slice(0, 10)}</td>
              </tr>))}</tbody>
          </table>
        </Card>
      ) : <EmptyState icon={Link2} title="The trail is empty" description="Saving a verdict in the Review queue, or opening Approvals, writes the first events." />}
    </div>
  );
}
