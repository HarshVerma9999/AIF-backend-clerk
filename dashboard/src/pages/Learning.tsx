import { useEffect, useState } from "react";
import { GraduationCap, LineChart } from "lucide-react";
import { api3, ApiError, type Learning as Data } from "@/lib/api";
import { Card } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { EmptyState, PageHeader } from "@/components/ui/page-header";

type Row = Record<string, unknown>;
const cell = (v: unknown) => (v === null || v === undefined ? "–" : typeof v === "object" ? JSON.stringify(v) : String(v));

// The curve file is A3's (results/learning.json). Its lists of rows are shown as they are, with no number typed here.
function tablesIn(x: unknown, name = "learning.json", depth = 0): [string, Row[]][] {
  if (Array.isArray(x) && x.length && x.every((r) => r && typeof r === "object" && !Array.isArray(r))) return [[name, x as Row[]]];
  if (x && typeof x === "object" && depth < 3) return Object.entries(x as Row).flatMap(([k, v]) => tablesIn(v, k, depth + 1));
  return [];
}
function Table({ rows }: { rows: Row[] }) {
  const cols = Array.from(new Set(rows.flatMap((r) => Object.keys(r)))).slice(0, 8);
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-xs">
        <thead className="text-left text-muted-foreground"><tr>{cols.map((c) => <th key={c} className="px-3 py-1.5 font-medium">{c.replace(/_/g, " ")}</th>)}</tr></thead>
        <tbody>{rows.slice(0, 40).map((r, i) => <tr key={i} className="border-t border-border">{cols.map((c) => <td key={c} className="px-3 py-1.5 font-mono">{cell(r[c])}</td>)}</tr>)}</tbody>
      </table>
    </div>
  );
}

export default function Learning() {
  const [d, setD] = useState<Data | null>(null);
  const [err, setErr] = useState("");
  useEffect(() => { api3.learning().then(setD).catch((e) => setErr(e instanceof ApiError ? e.message : String(e))); }, []);
  if (err) return <EmptyState icon={GraduationCap} title="Learning didn't load" description={err} />;
  if (!d) return <p className="text-sm text-muted-foreground">Loading…</p>;
  const last = d.rounds[d.rounds.length - 1];
  const tables = tablesIn(d.curve);
  return (
    <div className="space-y-5">
      <PageHeader title="Learning" description="The matcher learns from the clerk's verdicts in guarded rounds (A3). A new model is promoted only if it keeps the stated limit on wrong matches and pairs no fewer records." />
      <div className="grid gap-4 sm:grid-cols-4">
        <Card className="p-5"><p className="text-xs text-muted-foreground">Verdicts from a real clerk</p><p className="mt-1 font-mono text-2xl font-semibold">{d.verdicts_real}</p></Card>
        <Card className="p-5"><p className="text-xs text-muted-foreground">Verdicts from the simulated clerk</p><p className="mt-1 font-mono text-2xl font-semibold">{d.verdicts_simulated}</p></Card>
        <Card className="p-5"><p className="text-xs text-muted-foreground">Held for a second person</p><p className="mt-1 font-mono text-2xl font-semibold">{d.held_count ?? "–"}</p></Card>
        <Card className="p-5"><p className="text-xs text-muted-foreground">Model in use</p><p className="mt-1 truncate font-mono text-sm font-semibold">{d.model_version || "–"}</p><p className="mt-1 text-xs text-muted-foreground">Verdicts used up to {d.verdicts_through ?? "none yet"}</p></Card>
      </div>
      <Card className="p-5">
        <h2 className="text-sm font-semibold">Last learning round</h2>
        {last ? (
          <div className="mt-2 space-y-1 text-sm">
            <Badge variant={last.promoted ? "positive" : "warning"}>{last.promoted ? "Promoted" : "Kept the old model"}</Badge>
            <p className="text-muted-foreground">{cell(last.reason)}{last.time ? ` · ${cell(last.time)}` : ""}</p>
            <p className="text-xs text-muted-foreground">{d.rounds.length} round{d.rounds.length === 1 ? "" : "s"} in learning_log.jsonl.</p>
          </div>
        ) : <p className="mt-2 text-sm text-muted-foreground">No learning round yet. A person starts one after enough verdicts are saved.</p>}
        <p className="mt-3 rounded-lg bg-muted/50 p-3 text-xs text-muted-foreground">Retraining is a batch job a person starts, never live: <span className="font-mono text-foreground">{d.command}</span></p>
      </Card>
      {tables.length ? tables.map(([name, rows]) => (
        <Card key={name} className="p-5"><h2 className="mb-2 text-sm font-semibold">Learning curve · {name.replace(/_/g, " ")}</h2><Table rows={rows} /><p className="mt-2 text-xs text-muted-foreground">From results/{d.curve_file} (A3).</p></Card>
      )) : <EmptyState icon={LineChart} title="No learning curve yet" description={`A3 Phase 5 writes results/${d.curve_file}: the wrong-match count per round for a careful clerk and for a clerk who is wrong 5% of the time.`} />}
    </div>
  );
}
