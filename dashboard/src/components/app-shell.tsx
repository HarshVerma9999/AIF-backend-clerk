import { NavLink, Outlet } from "react-router-dom";
import { CheckCheck, FlaskConical, GraduationCap, LayoutDashboard, Link2, ListChecks, ShieldCheck } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { useClerk } from "@/components/clerk";
import { cn } from "@/lib/utils";
import { DEMO } from "@/lib/api";

const NAV = [
  { to: "/app/overview", label: "Overview", icon: LayoutDashboard },
  { to: "/app/review", label: "Review queue", icon: ListChecks },
  { to: "/app/audit-sample", label: "Audit sample", icon: ShieldCheck },
  { to: "/app/approvals", label: "Approvals", icon: CheckCheck },
  { to: "/app/learning", label: "Learning", icon: GraduationCap },
  { to: "/app/audit-trail", label: "Audit trail", icon: Link2 },
];

function Logo() {
  return (
    <svg viewBox="0 0 32 32" className="h-7 w-7" aria-hidden>
      <defs><linearGradient id="cf-g" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor="hsl(var(--accent))" /><stop offset="1" stopColor="#0B8BC9" /></linearGradient></defs>
      <rect x="1.5" y="1.5" width="29" height="29" rx="8" fill="url(#cf-g)" opacity="0.14" />
      <rect x="1.5" y="1.5" width="29" height="29" rx="8" fill="none" stroke="url(#cf-g)" strokeWidth="1.5" />
      <rect x="7" y="10" width="18" height="12" rx="2.5" fill="none" stroke="url(#cf-g)" strokeWidth="2" />
      <line x1="18.5" y1="10" x2="18.5" y2="22" stroke="url(#cf-g)" strokeWidth="2" strokeDasharray="2 1.6" />
    </svg>
  );
}

export function AppShell() {
  const [clerk, setClerk] = useClerk();
  return (
    <div className="flex min-h-dvh bg-background">
      <aside className="sticky top-0 hidden h-dvh w-64 shrink-0 flex-col border-r border-border bg-card/40 lg:flex">
        <div className="flex h-16 items-center gap-2 px-5"><Logo /><span className="text-[15px] font-semibold tracking-tight">Counter<span className="text-accent">foil</span></span></div>
        <nav className="mt-2 flex flex-col gap-1 px-3" aria-label="Main">
          {NAV.map(({ to, label, icon: Icon }) => (
            <NavLink key={to} to={to} className={({ isActive }) => cn(
              "flex items-center gap-3 rounded-lg border px-3 py-2.5 text-sm font-medium transition-colors",
              isActive ? "border-accent/30 bg-accent/10 text-foreground [&_svg]:text-accent" : "border-transparent text-muted-foreground hover:bg-muted hover:text-foreground")}>
              <Icon className="h-[18px] w-[18px]" />{label}
            </NavLink>
          ))}
        </nav>
        <div className="mt-auto p-4">
          <div className="rounded-lg border border-border bg-muted/40 p-3 text-xs text-muted-foreground">
            <p className="font-medium text-foreground">Demo workspace</p>
            <p className="mt-0.5">Simulated data only. A person approves every action.</p>
          </div>
        </div>
      </aside>
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex h-16 items-center justify-between gap-4 border-b border-border bg-background/80 px-4 backdrop-blur-md sm:px-6">
          <span className="text-sm text-muted-foreground">Trial run · easy profile</span>
          <div className="flex items-center gap-2">
            <Badge variant="warning"><FlaskConical className="h-3.5 w-3.5" />Simulated data</Badge>
            <button onClick={() => { setClerk(""); window.location.reload(); }} title="Change reviewer"
              className="rounded-lg border border-border px-3 py-1.5 text-xs font-medium text-muted-foreground hover:bg-muted hover:text-foreground">{clerk}</button>
          </div>
        </header>
        {DEMO && (
          <div role="status" className="border-b border-warning/30 bg-warning/10 px-4 py-2 text-xs text-foreground sm:px-6">
            <span className="font-medium">Demo mode:</span> a snapshot of the trial run, built by <span className="font-mono">python3 -m src.api.snapshot</span>. Anything you save stays in this browser; nothing is sent or written anywhere.
          </div>
        )}
        <main className="min-w-0 flex-1 p-4 sm:p-6"><Outlet /></main>
      </div>
    </div>
  );
}
