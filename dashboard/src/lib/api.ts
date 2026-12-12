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

async function call<T>(path: string, init?: RequestInit): Promise<T> {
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
