import { useCallback, useEffect, useState } from "react";
import { ShieldAlert, ShieldCheck } from "lucide-react";
import { api3, ApiError, pct, type AuditSample as Data } from "@/lib/api";
import { useClerk } from "@/components/clerk";
import { Card } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { EmptyState, PageHeader } from "@/components/ui/page-header";

const limitText = (a: number | null) => (a ? `1 in ${Math.round(1 / a).toLocaleString("en-GB")}` : "not stated");

export default function AuditSample() {
  const [clerk] = useClerk();
  const [d, setD] = useState<Data | null>(null);
  const [err, setErr] = useState("");
  const [msg, setMsg] = useState("");
  const load = useCallback(() => { setErr(""); api3.auditSample().then(setD).catch((e) => setErr(e instanceof ApiError ? e.message : String(e))); }, []);
  useEffect(() => { load(); }, [load]);
  const check = async (o: string, t: string, result: "confirmed" | "rejected") => {
    setMsg("");
    try { setD(await api3.check(o, t, result, clerk)); } catch (e) { setMsg(e instanceof ApiError ? e.message : "Couldn't save. Try again."); }
  };
  if (err) return <EmptyState icon={ShieldAlert} title="The audit sample didn't load" description={err} />;
  if (!d) return <p className="text-sm text-muted-foreground">Loading the audit sample…</p>;
  const over = d.upper95 !== null && d.limit !== null && d.upper95 > d.limit;
  return (
    <div className="space-y-5">
      <PageHeader title="Audit sample" description="Net 1 of the safety net (H3): a person checks a random share of today's automatic matches, plus the lowest-scoring ones. The random part gives a measured share of wrong matches with an exact upper bound." />
      {d.alarm && (
        <div role="alert" className="flex items-start gap-3 rounded-xl border border-danger/40 bg-danger/10 p-4 text-sm">
          <ShieldAlert className="mt-0.5 h-4 w-4 text-danger" />
          <p><span className="font-semibold">Automatic matching is paused until a person looks.</span> H3's rule raised the alarm in <span className="font-mono">{d.safety_file}</span>.</p>
        </div>
      )}
      <Card className="grid gap-4 p-5 sm:grid-cols-4">
        <div><p className="text-xs text-muted-foreground">Random checks done</p><p className="mt-1 font-mono text-2xl font-semibold">{d.checked}</p></div>
        <div><p className="text-xs text-muted-foreground">Found wrong</p><p className="mt-1 font-mono text-2xl font-semibold">{d.wrong}</p></div>
        <div><p className="text-xs text-muted-foreground">95% upper bound on wrong matches</p><p className="mt-1 font-mono text-2xl font-semibold">{d.upper95 === null ? "–" : pct(d.upper95, 2)}</p></div>
        <div><p className="text-xs text-muted-foreground">Stated limit</p><p className="mt-1 font-mono text-2xl font-semibold">{limitText(d.limit)}</p></div>
        <p className="text-xs text-muted-foreground sm:col-span-4">
          {d.checked === 0 ? "No random check yet, so there is no bound to show." :
            `${d.wrong} wrong in ${d.checked} random checks. With 95% confidence the share of wrong automatic matches is at most ${pct(d.upper95 ?? 1, 2)}${over ? ", which is still above the stated limit: more checks are needed before the sample alone can show the limit holds." : ", within the stated limit."}`}
          {" "}The bound is plain code: <span className="font-mono">src.common.stats.cp_upper</span>.
        </p>
      </Card>
      {!d.available ? (
        <EmptyState icon={ShieldCheck} title="No audit sample yet"
          description={`Harsh's safety net (H3) picks the sample. Once it runs, today's picks appear here for you to confirm or reject. Command: ${d.command}`} />
      ) : (
        <Card className="overflow-x-auto p-0">
          {msg && <p role="alert" className="border-b border-border px-4 py-2 text-sm text-danger">{msg}</p>}
          <table className="w-full text-sm">
            <thead className="bg-muted/50 text-left text-xs text-muted-foreground">
              <tr><th className="px-4 py-2">Our booking</th><th className="px-4 py-2">Broker confirmation</th><th className="px-4 py-2">Score</th><th className="px-4 py-2">Picked because</th><th className="px-4 py-2">Your check</th></tr>
            </thead>
            <tbody>
              {d.rows.map((r) => (
                <tr key={`${r.ours_id}|${r.theirs_id}`} className="border-t border-border">
                  <td className="px-4 py-2 font-mono text-xs">{r.ours_id}</td><td className="px-4 py-2 font-mono text-xs">{r.theirs_id}</td>
                  <td className="px-4 py-2 font-mono text-xs">{r.score}</td>
                  <td className="px-4 py-2 text-xs">{r.picked_because === "lowest_score" ? "Lowest score" : "Random"}</td>
                  <td className="px-4 py-2">
                    {r.result ? <Badge variant={r.result === "confirmed" ? "positive" : "warning"}>{r.result === "confirmed" ? "Confirmed" : "Wrong match"} · {r.clerk}</Badge> : (
                      <div className="flex gap-2">
                        <Button size="sm" variant="secondary" onClick={() => check(r.ours_id, r.theirs_id, "confirmed")}>Confirm</Button>
                        <Button size="sm" variant="danger" onClick={() => check(r.ours_id, r.theirs_id, "rejected")}>Wrong match</Button>
                      </div>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}
    </div>
  );
}
