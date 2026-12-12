"use client";

import type { ReactNode } from "react";

export function Card({ title, action, children, className = "" }: { title?: string; action?: ReactNode; children: ReactNode; className?: string }) {
  return (
    <section className={`card ${className}`}>
      {(title || action) && (
        <header className="mb-3 flex items-center justify-between gap-2">
          {title && <h2 className="text-sm font-semibold text-slate-200">{title}</h2>}
          {action}
        </header>
      )}
      {children}
    </section>
  );
}

export function Stat({ label, value, hint, tone = "neutral" }: { label: string; value: ReactNode; hint?: string; tone?: "neutral" | "gain" | "loss" }) {
  const toneClass = tone === "gain" ? "text-emerald-400" : tone === "loss" ? "text-rose-400" : "text-slate-100";
  return (
    <div className="card">
      <div className="text-xs text-slate-400">{label}</div>
      <div className={`stat-value mt-1 ${toneClass}`}>{value}</div>
      {hint && <div className="mt-1 text-[11px] text-slate-500">{hint}</div>}
    </div>
  );
}

const TONES: Record<string, string> = {
  green: "bg-emerald-500/15 text-emerald-300",
  red: "bg-rose-500/15 text-rose-300",
  amber: "bg-amber-500/15 text-amber-300",
  blue: "bg-sky-500/15 text-sky-300",
  slate: "bg-slate-500/15 text-slate-300",
  violet: "bg-violet-500/15 text-violet-300",
};

export function Badge({ children, tone = "slate" }: { children: ReactNode; tone?: keyof typeof TONES }) {
  return <span className={`badge ${TONES[tone] ?? TONES.slate}`}>{children}</span>;
}

export function Table({ head, children }: { head: string[]; children: ReactNode }) {
  return (
    <div className="table-wrap">
      <table className="data">
        <thead>
          <tr>
            {head.map((h) => (
              <th key={h}>{h}</th>
            ))}
          </tr>
        </thead>
        <tbody>{children}</tbody>
      </table>
    </div>
  );
}

export function Empty({ text }: { text: string }) {
  return <div className="rounded-lg border border-dashed border-white/10 px-4 py-8 text-center text-sm text-slate-500">{text}</div>;
}

export function Loading({ text = "جارٍ التحميل…" }: { text?: string }) {
  return <div className="py-8 text-center text-sm text-slate-400">{text}</div>;
}

export function ErrorBox({ message }: { message: string }) {
  return <div className="rounded-lg border border-rose-500/30 bg-rose-500/10 px-3 py-2 text-sm text-rose-200">{message}</div>;
}

export function WarnBox({ children }: { children: ReactNode }) {
  return <div className="banner-warn">{children}</div>;
}

export function Sparkline({ values, height = 48 }: { values: number[]; height?: number }) {
  if (!values || values.length < 2) return <div className="text-xs text-slate-500">—</div>;
  const min = Math.min(...values);
  const max = Math.max(...values);
  const span = max - min || 1;
  const width = 240;
  const points = values
    .map((v, i) => {
      const x = (i / (values.length - 1)) * width;
      const y = height - ((v - min) / span) * (height - 4) - 2;
      return `${x.toFixed(1)},${y.toFixed(1)}`;
    })
    .join(" ");
  const up = values[values.length - 1] >= values[0];
  return (
    <svg viewBox={`0 0 ${width} ${height}`} className="w-full" preserveAspectRatio="none" aria-hidden>
      <polyline points={points} fill="none" stroke={up ? "#34d399" : "#fb7185"} strokeWidth="1.6" />
    </svg>
  );
}

export function Progress({ value, max, tone = "emerald" }: { value: number; max: number; tone?: string }) {
  const pct = max > 0 ? Math.min(100, Math.max(0, (value / max) * 100)) : 0;
  return (
    <div className="h-2 w-full overflow-hidden rounded-full bg-white/10">
      <div className={`h-full rounded-full bg-${tone}-500`} style={{ width: `${pct}%`, backgroundColor: tone === "emerald" ? "#10b981" : "#f43f5e" }} />
    </div>
  );
}
