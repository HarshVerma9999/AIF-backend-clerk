export type Verdict = "same_trade" | "not_same_trade" | "partner_is_other_record" | "real_break" | "false_alarm" | "system_wrong";

export const VERDICTS: { code: Verdict; label: string }[] = [
  { code: "same_trade", label: "Same trade" },
  { code: "not_same_trade", label: "Not the same trade" },
  { code: "partner_is_other_record", label: "Partner is another record" },
  { code: "real_break", label: "Real break of this type" },
  { code: "false_alarm", label: "False alarm" },
  { code: "system_wrong", label: "The system was wrong" },
];

export const BREAK_TYPES = ["Price", "Quantity", "Fee", "Date", "Account", "Missing", "Duplicate"] as const;

export type CaseStatus = "not_sure" | "unpaired";

export interface CaseRow {
  case_id: string; record_id: string; source: "ours" | "theirs"; status: CaseStatus; reason: string;
  broker: string; score: number | null; partner_id: string; first_difference: string; n_rivals: number;
}
export interface FieldDiff { field: string; label: string; ours: string; theirs: string; differs: boolean; why: string }
export type RecordFields = Record<string, string>;
export interface FeedbackRow {
  case_id: string; ours_id: string; theirs_id: string; verdict: Verdict; break_type: string;
  note: string; clerk: string; time: string; model_version: string;
}
export interface CaseDetail {
  case_id: string; status: CaseStatus; reason: string; source: "ours" | "theirs"; record_id: string; broker: string;
  ours: RecordFields | null; theirs: RecordFields | null; score: number | null; fields: FieldDiff[];
  rivals: { record_id: string; score: number; record: RecordFields | null }[];
  model_version: string; notes: { note: string; clerk: string; time: string; verdict: Verdict; case_id: string }[];
  history: FeedbackRow[];
}
export interface FeedbackIn {
  case_id: string; ours_id: string; theirs_id: string; verdict: Verdict; break_type: string; note: string; clerk: string;
}

export class ApiError extends Error {}

// A production build (Vercel) is demo mode unless VITE_DATA_MODE=live; `npm run dev` is live mode.
export const DEMO = (import.meta.env.VITE_DATA_MODE ?? (import.meta.env.PROD ? "demo" : "live")) === "demo";

async function call<T>(path: string, init?: RequestInit): Promise<T> {
  if (DEMO) {
    const { demoCall } = await import("@/lib/demo");
    try { return (await demoCall(path, init)) as T; } catch (e) { throw new ApiError((e as Error).message); }
  }
  let r: Response;
  try {
    r = await fetch(path, { headers: { "Content-Type": "application/json" }, ...init });
  } catch {
    throw new ApiError("Can't reach the clerk API. Start it with: python3 -m uvicorn src.api.main:app --reload");
  }
  if (!r.ok) {
    const body = await r.json().catch(() => ({}));
    throw new ApiError(typeof body.detail === "string" ? body.detail : `The API answered ${r.status}.`);
  }
  return r.json() as Promise<T>;
}

export const api = {
  cases: (status: CaseStatus) => call<CaseRow[]>(`/api/cases?status=${status}`),
  caseDetail: (id: string) => call<CaseDetail>(`/api/cases/${id}`),
  saveFeedback: (body: FeedbackIn) => call<FeedbackRow>("/api/feedback", { method: "POST", body: JSON.stringify(body) }),
  feedback: () => call<FeedbackRow[]>("/api/feedback"),
};

export const MAIN_METHOD = "Exact + LightGBM, stated limit";
export const pct = (x: number, dp = 1) => `${(100 * x).toFixed(dp)}%`;

export interface MethodResult {
  auto_matches: number; wrong_auto_matches: number; wrong_share_upper95: number; confirmations: number;
  share_of_confirmations_auto_matched: number; share_sent_to_person: number; share_unpaired_to_break_queue: number;
}
export interface LimitEntry {
  threshold: number | null; grid_floor: number; certified: boolean; binds: boolean; zero_wrong_matches_needed_to_certify: number;
  loosest_tested: { threshold: number; auto_matches: number; wrong: number; upper95: number; exact_matches: number; model_matches: number };
}
export interface Overview {
  run: string; profile: string; counts: Record<string, Record<string, number>>;
  validate: Record<string, MethodResult> | null; limit: Record<string, LimitEntry> | null;
  model: { model_version?: string; alpha?: number }; source_file: string;
  status_row: { pending_approvals: number | null; verdicts_real: number; verdicts_simulated: number; chain_ok: boolean; events: number };
}
export interface DeskDraft {
  case_id: string; to: string; subject: string; body: string; sha256: string; evidence_ids: string[];
  finding: { break_type: string | null; cause: string | null; confidence: number | null };
  verifier: { passed: boolean | null; problems: string[] };
}
export interface DeskView {
  summary: { label: string; loaded: boolean; day?: string; routes?: Record<string, number>; pending?: number; sent?: number; kill_switch?: boolean };
  pending: DeskDraft[];
  decided: { seq: number; at: string; actor: string; kind: string; case_id: string; note: string; to: string }[];
}
export interface AuditEvent { seq: number; at: string; day: string; actor: string; kind: string; case_id: string; payload: Record<string, unknown>; prev_hash: string; hash: string }
export interface VerifyResult { ok: boolean; first_bad: number | null; checked: number }

export const api2 = {
  overview: () => call<Overview>("/api/overview"),
  desk: () => call<DeskView>("/api/approvals"),
  approve: (caseId: string, clerk: string, editedBody?: string) =>
    call<{ sent: boolean }>(`/api/approvals/${caseId}/approve`, { method: "POST", body: JSON.stringify({ clerk, edited_body: editedBody ?? null }) }),
  reject: (caseId: string, clerk: string, note: string) =>
    call<{ sent: boolean }>(`/api/approvals/${caseId}/reject`, { method: "POST", body: JSON.stringify({ clerk, note }) }),
  auditTrail: (limit = 300) => call<AuditEvent[]>(`/api/audit-trail?limit=${limit}`),
  verify: () => call<VerifyResult>("/api/audit-trail/verify"),
};

export interface AuditSampleRow { ours_id: string; theirs_id: string; score: string; picked_because: string; result: string; clerk: string }
export interface AuditSample {
  available: boolean; rows: AuditSampleRow[]; checked: number; wrong: number; upper95: number | null; limit: number | null;
  alarm: boolean; safety_file: string | null; command: string;
}
export interface Learning {
  verdicts_real: number; verdicts_simulated: number; model_version: string; verdicts_through: string | null;
  rounds: Record<string, unknown>[]; held: Record<string, string>[]; held_count: number | null;
  curve: unknown; curve_file: string; command: string;
}

export const api3 = {
  auditSample: () => call<AuditSample>("/api/audit-sample"),
  check: (ours_id: string, theirs_id: string, result: "confirmed" | "rejected", clerk: string) =>
    call<AuditSample>("/api/audit-sample/check", { method: "POST", body: JSON.stringify({ ours_id, theirs_id, result, clerk }) }),
  learning: () => call<Learning>("/api/learning"),
};
