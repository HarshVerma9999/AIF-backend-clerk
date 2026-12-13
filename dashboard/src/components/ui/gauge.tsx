import { useEffect, useState } from "react";

export function Gauge({ value, label, sub, color = "hsl(var(--accent))", size = 112 }: { value: number | null; label: string; sub?: string; color?: string; size?: number }) {
  const stroke = 9, r = (size - stroke) / 2, c = 2 * Math.PI * r;
  const pctv = value == null ? 0 : Math.max(0, Math.min(1, value));
  const [shown, setShown] = useState(0);
  useEffect(() => { const t = setTimeout(() => setShown(pctv), 60); return () => clearTimeout(t); }, [pctv]);
  return (
    <div className="flex flex-col items-center">
      <div className="relative" style={{ width: size, height: size }}>
        <svg width={size} height={size} className="-rotate-90" role="img" aria-label={`${label}: ${value == null ? "pending" : (pctv * 100).toFixed(1) + "%"}`}>
          <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="hsl(var(--muted))" strokeWidth={stroke} />
          <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke={color} strokeWidth={stroke} strokeLinecap="round"
            strokeDasharray={c} strokeDashoffset={c - c * shown} style={{ transition: "stroke-dashoffset 1s ease-out" }} />
        </svg>
        <div className="absolute inset-0 flex items-center justify-center">
          <span className="font-mono text-xl font-semibold tabular">{value == null ? "—" : `${(pctv * 100).toFixed(1)}%`}</span>
        </div>
      </div>
      <span className="mt-2 text-xs font-medium text-muted-foreground">{label}</span>
      {sub && <span className="font-mono text-[11px] text-muted-foreground/80">{sub}</span>}
    </div>
  );
}
