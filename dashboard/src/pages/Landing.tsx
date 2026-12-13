// The landing page (route /): the approved paper-counterfoil hero. Every number comes from the results file,
// through /api/overview (in demo mode, from the snapshot). The slips themselves are fixed samples.
import { lazy, Suspense, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { X } from "lucide-react";
import { api2, MAIN_METHOD, pct, type Overview } from "@/lib/api";
import { TRADES, type InfoKind } from "@/landing/samples";

const HeroCanvas = lazy(() => import("@/landing/HeroCanvas"));
const n = (x: number) => x.toLocaleString("en-GB");

function numbers(o: Overview | null) {
  const m = o?.validate?.[MAIN_METHOD];
  if (!o || !m) return null;
  const lim = o.limit?.["0.001"];
  const alpha = o.model.alpha ?? 0.001;
  return { total: m.confirmations, matched: m.auto_matches, notSure: Math.round(m.share_sent_to_person * m.confirmations),
    wrong: m.wrong_auto_matches, upper: m.wrong_share_upper95, limit: `1 in ${n(Math.round(1 / alpha))}`, perLimit: Math.round(1 / alpha),
    certified: !!lim?.certified, have: lim?.loosest_tested.auto_matches ?? 0, need: lim?.zero_wrong_matches_needed_to_certify ?? 0 };
}
type Nums = NonNullable<ReturnType<typeof numbers>>;

const Row = ({ k, v, d }: { k: string; v: string; d?: boolean }) => (
  <tr className="border-t border-[#EEF2F6]"><td className="w-[44%] py-1 text-muted-foreground">{k}</td><td className={`py-1 font-mono ${d ? "font-semibold text-warning" : ""}`}>{v}</td></tr>
);
const Tag = ({ children, tone = "ok" }: { children: React.ReactNode; tone?: "ok" | "warn" }) => (
  <span className={`rounded-lg px-2.5 py-1.5 text-xs font-medium ${tone === "ok" ? "bg-accent/10 text-accent" : "bg-warning/10 text-warning"}`}>{children}</span>
);

function CardBody({ kind, x }: { kind: InfoKind; x: Nums | null }) {
  const tr = TRADES[0];
  if (kind === "ours" || kind === "broker") {
    const o = kind === "ours";
    return (<>
      <h4 className="text-sm font-semibold">{o ? "Our booking" : "Broker confirmation"} <span className="font-mono font-medium text-muted-foreground">{o ? "BK" : "CF"}-{tr.ref.slice(3)}-{o ? "A" : "B"}</span></h4>
      <p className="mb-2 text-xs text-muted-foreground">{o ? "From desk LDN-EQ-2" : "From Broker F"} · sample slip, simulated</p>
      <table className="w-full text-xs"><tbody><Row k="Instrument" v={tr.isin} /><Row k="Side" v={tr.side} /><Row k="Quantity" v={tr.qty} /><Row k="Price GBp" v={tr.px} /><Row k="Exec time" v={tr.t} /><Row k="Order ref" v={tr.ref} /><Row k="Settles" v="14 Dec 2026, T+1" /></tbody></table>
      <div className="mt-2.5 flex flex-wrap gap-1.5"><Tag>Matched by exact rules · every field equal</Tag></div>
    </>);
  }
  if (kind === "ns") return (<>
    <h4 className="text-sm font-semibold">Sample case <span className="font-mono font-medium text-warning">Not sure</span></h4>
    <p className="mb-2 text-xs text-muted-foreground">Score below the threshold · Broker C · sample slip, simulated</p>
    <table className="w-full text-xs"><tbody><Row k="Quantity, our booking" v="1,250" /><Row k="Quantity, broker" v="1,520" d /><Row k="Why it differs" v="same digits, order differs" /><Row k="Other fields" v="all equal" /></tbody></table>
    <div className="mt-2.5 flex flex-wrap gap-1.5">
      <Link to="/app/review" className="rounded-lg bg-foreground px-2.5 py-1.5 text-xs font-medium text-background">Open the review queue →</Link>
      <Tag tone="warn">{x ? `${n(x.notSure)} cases wait for a person` : "Waiting for a person"}</Tag>
    </div>
  </>);
  if (kind === "inc") { const t = TRADES[3]; return (<>
    <h4 className="text-sm font-semibold">Joining now <span className="font-mono font-medium text-muted-foreground">OR-{t.ref.slice(3)}</span></h4>
    <p className="mb-2 text-xs text-muted-foreground">Our booking BK-{t.ref.slice(3)}-A meets confirmation CF-{t.ref.slice(3)}-B · sample</p>
    <table className="w-full text-xs"><tbody><Row k="Instrument" v={t.isin} /><Row k="Side" v={t.side} /><Row k="Quantity" v={t.qty} /><Row k="Price GBp" v={t.px} /><Row k="Exec time" v={t.t} /></tbody></table>
    <div className="mt-2.5 flex flex-wrap gap-1.5"><Tag>Exact rules pair it · goes on the stack</Tag></div>
  </>); }
  return (<>
    <h4 className="text-sm font-semibold">Matched stack</h4>
    <p className="mb-2 text-xs text-muted-foreground">Trial run · validation days · simulated data</p>
    {x ? (
      <table className="w-full text-xs"><tbody>
        <Row k="Matched by itself" v={`${n(x.matched)} of ${n(x.total)}`} /><Row k="Wrong automatic matches" v={String(x.wrong)} />
        <Row k="95% upper bound" v={pct(x.upper, 2)} /><Row k="Stated limit" v={x.limit} />
        <Row k="Limit certified?" v={x.certified ? "yes" : `not yet: ${n(x.have)} of ${n(x.need)}`} />
      </tbody></table>
    ) : <p className="text-xs text-muted-foreground">The results file isn't available, so no numbers are shown.</p>}
    <div className="mt-2.5 flex flex-wrap gap-1.5"><Link to="/app/overview" className="rounded-lg bg-accent px-2.5 py-1.5 text-xs font-medium text-white">See all results →</Link></div>
  </>);
}

export default function Landing() {
  const [o, setO] = useState<Overview | null>(null);
  const [settled, setSettled] = useState(false);
  const [fonts, setFonts] = useState(false);
  const [sel, setSel] = useState<InfoKind | null>(null);
  useEffect(() => { api2.overview().then(setO).catch(() => setO(null)).finally(() => setSettled(true)); }, []);
  useEffect(() => {
    Promise.all(['600 40px "JetBrains Mono"', '500 40px "JetBrains Mono"', "600 40px Inter", "500 40px Inter"].map((f) => document.fonts.load(f)))
      .catch(() => undefined).finally(() => setFonts(true));
  }, []);
  useEffect(() => { const f = (e: KeyboardEvent) => { if (e.key === "Escape") setSel(null); }; addEventListener("keydown", f); return () => removeEventListener("keydown", f); }, []);
  const x = numbers(o);
  const dash = "–";
  const stampLine = x ? `${x.wrong} WRONG · LIMIT 1/${x.perLimit}` : "SIMULATED DATA";
  return (
    <div className="min-h-dvh bg-background text-foreground">
      <section className="relative min-h-[720px] overflow-hidden">
        <div className="cf-grid-bg absolute inset-0" aria-hidden="true" />
        <nav className="relative z-[2] flex items-center gap-5 px-6 py-[18px] sm:px-10">
          <Link to="/" className="flex items-center gap-2 text-[15px] font-semibold tracking-tight">
            <svg width="26" height="26" viewBox="0 0 32 32" aria-hidden="true"><defs><linearGradient id="cfg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor="#0F9F6E" /><stop offset="1" stopColor="#0B8BC9" /></linearGradient></defs><rect x="1.5" y="1.5" width="29" height="29" rx="8" fill="url(#cfg)" opacity=".14" /><rect x="1.5" y="1.5" width="29" height="29" rx="8" fill="none" stroke="url(#cfg)" strokeWidth="1.5" /><rect x="7" y="10" width="18" height="12" rx="2.5" fill="none" stroke="url(#cfg)" strokeWidth="2" /><line x1="18.5" y1="10" x2="18.5" y2="22" stroke="url(#cfg)" strokeWidth="2" strokeDasharray="2 1.6" /></svg>
            Counter<b className="font-semibold text-accent">foil</b>
          </Link>
          <Link to="/app/review" className="hidden text-[13px] text-muted-foreground hover:text-foreground sm:inline">Review queue</Link>
          <Link to="/app/overview" className="hidden text-[13px] text-muted-foreground hover:text-foreground sm:inline">Results</Link>
          <Link to="/app/audit-trail" className="hidden text-[13px] text-muted-foreground hover:text-foreground sm:inline">Audit trail</Link>
          <Link to="/app" className="ml-auto rounded-[10px] bg-accent px-3.5 py-2 text-[13px] font-medium text-white">Open dashboard</Link>
        </nav>
        <div className="relative z-[2] max-w-[600px] px-7 pt-6 min-[1180px]:px-12 min-[1180px]:pt-16">
          <span className="inline-flex items-center gap-1.5 rounded-full border border-accent/30 bg-accent/10 px-2.5 py-0.5 text-xs font-medium text-accent">● Trade reconciliation · stated error limit</span>
          <h1 className="my-[18px] text-[40px] font-semibold leading-[1.04] tracking-[-0.035em] min-[1180px]:text-[56px]">Every trade matched, or <span className="cf-grad">honestly marked not sure.</span></h1>
          <p className="max-w-[470px] text-base leading-relaxed text-muted-foreground">Counterfoil pairs each broker confirmation with your own booking, works to a stated limit of <span className="font-mono">{x ? x.limit : "1 in 1,000"}</span> wrong automatic matches, and sends every <em className="font-medium not-italic text-warning">doubtful case</em> to a person.</p>
          <div className="mt-[26px] flex flex-wrap gap-2.5">
            <Link to="/app" className="rounded-[10px] bg-accent px-[18px] py-3 text-sm font-medium text-white shadow-[0_8px_30px_-8px_rgba(15,159,110,.45)]">Open the dashboard →</Link>
            <Link to="/app/review" className="rounded-[10px] border border-border bg-white px-[18px] py-3 text-sm font-medium">See how it decides</Link>
          </div>
          <div className="mt-[22px] flex flex-wrap gap-x-[18px] gap-y-1 text-xs text-muted-foreground">
            {["Simulated data", x ? `${x.wrong} wrong automatic matches` : "Numbers from the results file", "A person approves every action"].map((t) => (
              <span key={t} className="before:mr-1.5 before:inline-block before:h-1.5 before:w-1.5 before:rounded-full before:bg-accent before:align-[1px] before:content-['']">{t}</span>
            ))}
          </div>
          <div className="relative z-[3] mt-[34px] flex max-w-[520px] gap-8 border-t border-border pt-[22px]">
            <div className="text-xs text-muted-foreground">Matched by itself<b className="mt-0.5 block font-mono text-[22px] font-semibold text-foreground">{x ? n(x.matched) : dash}</b></div>
            <div className="text-xs text-muted-foreground">Not sure, for a person<b className="mt-0.5 block font-mono text-[22px] font-semibold text-warning">{x ? n(x.notSure) : dash}</b></div>
            <div className="text-xs text-muted-foreground">Wrong automatic matches<b className="mt-0.5 block font-mono text-[22px] font-semibold text-positive">{x ? n(x.wrong) : dash}</b></div>
          </div>
          {x && <p className="mt-2 text-[11px] text-muted-foreground">Trial run, validation days, from results/{o?.source_file}.</p>}
        </div>
        <div className="relative z-[1] h-[440px] w-full min-[1180px]:absolute min-[1180px]:bottom-0 min-[1180px]:right-0 min-[1180px]:top-16 min-[1180px]:h-auto min-[1180px]:w-[64%]" aria-label="3D scene: matched trade slips on a stack, and a not-sure pair waiting for a person">
          <Suspense fallback={null}>{fonts && settled && <HeroCanvas stampLine={stampLine} selected={sel} onPick={setSel} />}</Suspense>
          <div className={`absolute right-7 top-3.5 z-[3] rounded-full border border-border bg-white/80 px-2.5 py-1 text-xs text-muted-foreground backdrop-blur transition-opacity ${sel ? "opacity-0" : "opacity-100"}`}>Click a slip or the stack</div>
          <div role="dialog" aria-label="Details" aria-live="polite"
            className={`absolute bottom-7 right-7 z-[5] w-[330px] max-w-[calc(100%-2rem)] rounded-[14px] border border-border bg-white/95 px-4 py-3.5 shadow-[0_18px_50px_-20px_rgba(41,56,92,.35)] backdrop-blur-md transition-all duration-200 ${sel ? "translate-y-0 opacity-100" : "pointer-events-none translate-y-2 opacity-0"}`}>
            <button onClick={() => setSel(null)} aria-label="Close details" className="absolute right-2.5 top-2 p-1 text-muted-foreground hover:text-foreground"><X className="h-4 w-4" /></button>
            {sel && <CardBody kind={sel} x={x} />}
          </div>
        </div>
      </section>
    </div>
  );
}
