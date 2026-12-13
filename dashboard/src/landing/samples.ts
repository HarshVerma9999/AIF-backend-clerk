// The fixed sample slips shown on the landing page. Samples, labelled as samples; not data from a run.
export type InfoKind = "ours" | "broker" | "stack" | "ns" | "inc";
export interface Trade { isin: string; side: string; qty: string; px: string; t: string; ref: string; brk: string }

export const TRADES: Trade[] = [
  { isin: "GB00B7Q2M914", side: "BUY", qty: "3,600", px: "412.50", t: "10:42:17", ref: "OR-58213", brk: "BROKER F" },
  { isin: "GB00C3KD7R21", side: "SELL", qty: "500", px: "98.10", t: "11:05:44", ref: "OR-60742", brk: "BROKER N" },
  { isin: "GB00D9PL2X47", side: "BUY", qty: "1,250", px: "230.40", t: "12:18:03", ref: "OR-61190", brk: "BROKER C" },
  { isin: "GB00F1TR8M06", side: "SELL", qty: "2,400", px: "176.04", t: "13:27:51", ref: "OR-61873", brk: "BROKER H" },
];
