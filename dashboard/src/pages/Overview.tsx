import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { AlertTriangle, ArrowRight, CheckCheck, CircleCheck, GraduationCap, Link2, ShieldCheck, Target } from "lucide-react";
import { api, api2, ApiError, MAIN_METHOD, pct, type CaseRow, type Overview as OverviewData } from "@/lib/api";
import { Card } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Gauge } from "@/components/ui/gauge";
import { PageHeader } from "@/components/ui/page-header";

const METHODS = [["Exact rules only", "Exact rules"], ["Exact + tolerance rules", "Exact + tolerance"], [MAIN_METHOD, "Exact + model, stated limit"]] as const;
const n = (x: number) => x.toLocaleString("en-GB");

export default function Overview() {
  const [o, setO] = useState<OverviewData | null>(null);
  const [top, setTop] = useState<CaseRow[]>([]);
  const [err, setErr] = useState("");
  useEffect(() => {
    api2.overview().then(setO).catch((e) => setErr(e instanceof ApiError ? e.message : String(e)));
    api.cases("not_sure").then((r) => setTop(r.slice(0, 5))).catch(() => setTop([]));
  }, []);

  if (err) return <div className="space-y-5"><PageHeader title="Overview" /><Card className="border-danger/30 bg-danger/5 p-4 text-sm text-danger">{err}</Card></div>;
  if (!o) return <div className="space-y-5"><PageHeader title="Overview" /><p className="text-sm text-muted-foreground">Loading…</p></div>;

  const m = o.validate?.[MAIN_METHOD];
  const lim = o.limit?.["0.001"];
  const certified = Object.entries(o.limit ?? {}).filter(([, v]) => v.certified).map(([a]) => a);
  const total = m?.confirmations ?? 0;
  const toPerson = m ? Math.round(m.share_sent_to_person * total) : 0;
  const unpaired = m ? Math.round(m.share_unpaired_to_break_queue * total) : 0;
  const matched = m?.auto_matches ?? 0;
  const have = lim?.loosest_tested.auto_matches ?? 0;
  const need = lim?.zero_wrong_matches_needed_to_certify ?? 0;

  return (
    <div className="space-y-5">
      <PageHeader title="Overview" description="How the matcher did on the validation days, and what's waiting for a person.">
        <Link to="/app/review"><Button>Open review queue<ArrowRight /></Button></Link>
      </PageHeader>

      {m ? (
        <Card className="relative overflow-hidden p-6">
          <div className="grid-bg pointer-events-none absolute inset-0" />
          <div className="relative">
            <Badge variant="accent">Stated limit · 1 in 1,000</Badge>
            <p className="mt-3 text-2xl font-semibold tracking-tight"><span className="font-mono">{n(matched)}</span> of <span className="font-mono">{n(total)}</span> confirmations matched by themselves. <span className="text-warning"><span className="font-mono">{n(toPerson)}</span> need a person.</span></p>
            <p className="mt-1 text-sm text-muted-foreground">{m.wrong_auto_matches === 0 ? "No automatic match was wrong on these days." : `${m.wrong_auto_matches} automatic matches were wrong on these days.`} Anything the system wasn't sure about waits for a person.</p>
            <div className="mt-4 flex h-3 overflow-hidden rounded-full bg-muted" role="img" aria-label={`${matched} matched, ${toPerson} not sure, ${unpaired} not matched`}>
              <div className="bg-positive" style={{ width: `${(100 * matched) / total}%` }} />
              <div className="bg-warning" style={{ width: `${(100 * toPerson) / total}%` }} />
              <div className="bg-danger" style={{ width: `${(100 * unpaired) / total}%` }} />
            </div>
            <div className="mt-2 flex flex-wrap gap-4 text-xs text-muted-foreground">
              <span><span className="mr-1 inline-block h-2 w-2 rounded-full bg-positive" />Matched {n(matched)}</span>
              <span><span className="mr-1 inline-block h-2 w-2 rounded-full bg-warning" />Not sure {n(toPerson)}</span>
              <span><span className="mr-1 inline-block h-2 w-2 rounded-full bg-danger" />Not matched {n(unpaired)}</span>
            </div>
          </div>
        </Card>
      ) : <Card className="p-4 text-sm text-muted-foreground">The results file has no figures for the main method yet. Run: python3 run_stage3.py --run {o.run}</Card>}

      {m && (
        <Card className="grid grid-cols-1 gap-4 p-5 sm:grid-cols-4">
          <Gauge value={m.share_of_confirmations_auto_matched} label="Matched by itself" sub={`${n(matched)} of ${n(total)}`} />
          <Gauge value={m.share_sent_to_person} label="Sent to a person" sub={`${n(toPerson)} not sure`} color="hsl(var(--warning))" />
          <Gauge value={m.share_unpaired_to_break_queue} label="Not matched" sub={`${n(unpaired)} to break queue`} color="hsl(var(--danger))" />
          <div className="flex flex-col items-center justify-center text-center">
            <span className="font-mono text-3xl font-semibold text-positive">{m.wrong_auto_matches}</span>
            <span className="mt-1 text-xs font-medium text-muted-foreground">Wrong automatic matches</span>
            <span className="font-mono text-[11px] text-muted-foreground/80">95% bound {pct(m.wrong_share_upper95, 2)}</span>
          </div>
        </Card>
      )}

      <div className="grid gap-4 lg:grid-cols-2">
        {lim && (
          <Card className="p-5">
            <div className="mb-2 flex items-center gap-2"><Target className="h-4 w-4 text-accent" /><h3 className="text-sm font-semibold">Stated limit</h3>
              <Badge variant={lim.certified ? "positive" : "warning"} className="ml-auto">{lim.certified ? "Certified" : "Not yet certified"}</Badge></div>
            <p className="font-mono text-sm">1 in 1,000 wrong, 95% confidence</p>
            <p className="mt-1 text-sm text-muted-foreground">
              {lim.certified ? `Holds at threshold ${lim.threshold}.` : `At the loosest threshold tested there were ${n(have)} automatic matches on the calibration days, ${lim.loosest_tested.wrong} wrong; the 95% bound is ${pct(lim.loosest_tested.upper95, 2)}. Showing 1 in 1,000 needs ${n(need)} clean matches.`}
            </p>
            {!lim.certified && need > 0 && (<>
              <div className="mt-3 h-2 overflow-hidden rounded-full bg-muted"><div className="h-full rounded-full bg-accent" style={{ width: `${Math.min(100, (100 * have) / need)}%` }} /></div>
              <div className="mt-1 flex justify-between font-mono text-[11px] text-muted-foreground"><span>{n(have)}</span><span>{n(need)}</span></div>
            </>)}
            {certified.length > 0 && <p className="mt-3 text-xs text-muted-foreground"><CircleCheck className="mr-1 inline h-3.5 w-3.5 text-positive" />Certified: {certified.map((a) => `1 in ${n(Math.round(1 / Number(a)))}`).join(", ")}</p>}
          </Card>
        )}
        {o.validate && (
          <Card className="p-5">
            <h3 className="text-sm font-semibold">Three methods, same days</h3>
            <p className="mb-3 text-xs text-muted-foreground">Share of confirmations matched by itself, and wrong automatic matches.</p>
            <div className="space-y-3">
              {METHODS.map(([key, label]) => { const r = o.validate?.[key]; if (!r) return null; return (
                <div key={key}>
                  <div className="mb-1 flex justify-between text-xs"><span>{label}</span><span className="font-mono">{pct(r.share_of_confirmations_auto_matched)} · {r.wrong_auto_matches} wrong</span></div>
                  <div className="h-2 rounded-full bg-muted"><div className={key === MAIN_METHOD ? "h-full rounded-full bg-accent" : "h-full rounded-full bg-muted-foreground/40"} style={{ width: `${100 * r.share_of_confirmations_auto_matched}%` }} /></div>
                </div>); })}
            </div>
          </Card>
        )}
      </div>

      <Card className="p-5">
        <div className="mb-2 flex items-center gap-2"><h3 className="text-sm font-semibold">Waiting for you</h3><Badge variant="warning" className="ml-auto">{o.counts.theirs?.not_sure ?? 0} not sure</Badge></div>
        {top.length ? (
          <table className="w-full table-fixed text-left text-sm">
            <thead className="text-xs text-muted-foreground"><tr><th className="w-[20%] pb-2 font-medium">Case</th><th className="pb-2 font-medium">Why not sure</th><th className="w-[14%] pb-2 font-medium">Broker</th><th className="w-[22%] pb-2 font-medium">What differs</th></tr></thead>
            <tbody>{top.map((c) => (
              <tr key={c.case_id} className="border-t border-border/60"><td className="py-2 font-mono text-xs">{c.record_id}</td><td className="py-2 text-muted-foreground">{c.reason}</td><td className="py-2">{c.broker}</td>
                <td className="py-2 text-warning">{c.first_difference && <><AlertTriangle className="mr-1 inline h-3.5 w-3.5" />{c.first_difference}</>}</td></tr>))}</tbody>
          </table>
        ) : <p className="text-sm text-muted-foreground">Nothing waiting.</p>}
      </Card>

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Card className="p-4"><p className="text-xs uppercase tracking-wide text-muted-foreground"><ShieldCheck className="mr-1 inline h-3.5 w-3.5" />Audit sample</p><p className="mt-2 text-sm text-muted-foreground">Waiting for the safety-net output (H3)</p></Card>
        <Link to="/app/approvals"><Card className="p-4 hover:bg-muted/40"><p className="text-xs uppercase tracking-wide text-muted-foreground"><CheckCheck className="mr-1 inline h-3.5 w-3.5" />Approvals</p>
          {o.status_row.pending_approvals == null ? <p className="mt-2 text-sm text-muted-foreground">Open to run today's agent cases</p>
            : <><p className="mt-1 font-mono text-xl font-semibold">{o.status_row.pending_approvals}</p><p className="text-xs text-muted-foreground">drafts waiting · stand-in agents</p></>}</Card></Link>
        <Card className="p-4"><p className="text-xs uppercase tracking-wide text-muted-foreground"><GraduationCap className="mr-1 inline h-3.5 w-3.5" />Verdicts stored</p><p className="mt-1 font-mono text-xl font-semibold">{o.status_row.verdicts_real}</p><p className="text-xs text-muted-foreground">by people · {o.status_row.verdicts_simulated} simulated</p></Card>
        <Link to="/app/audit-trail"><Card className="p-4 hover:bg-muted/40"><p className="text-xs uppercase tracking-wide text-muted-foreground"><Link2 className="mr-1 inline h-3.5 w-3.5" />Audit trail</p><p className={`mt-2 text-sm ${o.status_row.chain_ok ? "text-positive" : "text-danger"}`}>{o.status_row.chain_ok ? `Chain intact · ${o.status_row.events} events` : "Chain broken"}</p></Card></Link>
      </div>

      <p className="font-mono text-[11px] text-muted-foreground">Numbers from results/{o.source_file} · model {o.model.model_version ?? "?"} · simulated data</p>
    </div>
  );
}
