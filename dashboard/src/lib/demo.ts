// Demo mode (VITE_DATA_MODE=demo, used on Vercel): every GET is answered from public/snapshot.json, written by
// `python3 -m src.api.snapshot`. Anything the clerk saves stays in this browser's localStorage. Nothing is sent.
const VERDICT_CODES = ["same_trade", "not_same_trade", "partner_is_other_record", "real_break", "false_alarm", "system_wrong"];
const BREAKS = ["Price", "Quantity", "Fee", "Date", "Account", "Missing", "Duplicate"];

type Json = any; // eslint-disable-line @typescript-eslint/no-explicit-any
interface Snapshot { generated: string; run: string; profile: string; routes: Record<string, Json> }
interface Local { feedback: Json[]; checks: Json[] }

const KEY = "counterfoil.demo";
let snap: Promise<Snapshot> | null = null;

export class DemoError extends Error {}

function load(): Promise<Snapshot> {
  snap ??= fetch("/snapshot.json").then((r) => {
    if (!r.ok) throw new DemoError("The demo snapshot is missing. Build it with: python3 -m src.api.snapshot");
    return r.json();
  });
  return snap;
}
function local(): Local {
  try { return { feedback: [], checks: [], ...JSON.parse(localStorage.getItem(KEY) || "{}") }; } catch { return { feedback: [], checks: [] }; }
}
const keep = (l: Local) => localStorage.setItem(KEY, JSON.stringify(l));
const now = () => new Date().toISOString().slice(0, 19);
const copy = <T,>(x: T): T => JSON.parse(JSON.stringify(x));

export async function snapshotInfo() { const s = await load(); return { generated: s.generated, run: s.run, profile: s.profile }; }

export async function demoCall(path: string, init?: RequestInit): Promise<unknown> {
  const s = await load();
  const method = (init?.method ?? "GET").toUpperCase();
  const body: Json = init?.body ? JSON.parse(String(init.body)) : {};
  const l = local();
  const real = l.feedback.filter((f) => f.clerk !== "simulated").length;

  if (method === "GET") {
    if (path.startsWith("/api/feedback")) return [...(s.routes["/api/feedback"] ?? []), ...l.feedback];
    const hit = s.routes[path] ?? (path.startsWith("/api/audit-trail?") ? s.routes["/api/audit-trail?limit=300"] : undefined);
    if (hit === undefined) throw new DemoError("This isn't in the demo snapshot. Run the dashboard locally to see it.");
    if (hit && typeof hit === "object" && "__error__" in hit) throw new DemoError(hit.detail);
    const out = copy(hit);
    if (path.startsWith("/api/cases/")) out.history = [...out.history, ...l.feedback.filter((f) => f.case_id === out.case_id)];
    if (path === "/api/overview") out.status_row.verdicts_real += real;
    if (path === "/api/learning") out.verdicts_real += real;
    if (path === "/api/audit-sample") {
      for (const r of out.rows) { const c = l.checks.find((x) => x.ours_id === r.ours_id && x.theirs_id === r.theirs_id); if (c) { r.result = c.result; r.clerk = c.clerk; } }
      out.checked += l.checks.length; out.wrong += l.checks.filter((c) => c.result === "rejected").length;
    }
    return out;
  }

  const clerk = String(body.clerk ?? "").trim();
  if (path === "/api/feedback") {
    if (!s.routes[`/api/cases/${body.case_id}`]) throw new DemoError("That case isn't in the demo snapshot.");
    if (!VERDICT_CODES.includes(body.verdict)) throw new DemoError("Pick one of the six verdicts.");
    if (!clerk) throw new DemoError("Enter your name before saving a verdict.");
    if (body.verdict === "real_break" && !BREAKS.includes(body.break_type)) throw new DemoError("Choose the break type.");
    const row = { ...body, clerk, break_type: body.verdict === "real_break" ? body.break_type : "", time: now(),
      model_version: s.routes["/api/health"]?.model_version ?? "" };
    l.feedback.push(row); keep(l);
    return row;
  }
  if (path === "/api/audit-sample/check") {
    if (!clerk) throw new DemoError("Enter your name before checking a match.");
    l.checks.push({ ...body, clerk, time: now() }); keep(l);
    return demoCall("/api/audit-sample");
  }
  if (path.startsWith("/api/approvals/")) {
    if (!clerk) throw new DemoError("Enter your name first.");
    if (path.endsWith("/reject") && !String(body.note ?? "").trim()) throw new DemoError("Give a reason for rejecting the draft.");
    throw new DemoError("Demo mode: nothing was sent and nothing was written. On the laptop, this decision goes through the approval gate and the stub writes it to the audit trail.");
  }
  throw new DemoError("Demo mode doesn't save this.");
}
