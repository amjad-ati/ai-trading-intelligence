"use client";

import { useMemo, useState } from "react";

import { fmtNum, toArabicDigits } from "@/lib/format";

type Snap = { ts: string; equity: number };

const W = 860;
const H = 240;
const PAD = { top: 18, bottom: 34, left: 16, right: 96 };

function fmtAxis(v: number) {
  return fmtNum(v, 0);
}

function fmtWhen(iso: string) {
  const d = new Date(iso);
  const date = toArabicDigits(d.toLocaleDateString("en-GB", { day: "2-digit", month: "2-digit" }));
  const time = toArabicDigits(d.toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit" }));
  return `${date} · ${time}`;
}

/** منحنى حقوق الملكية: محاور، خط رأس المال، تعبئة، ولون حسب الاتجاه + تلميح عند المرور. */
export default function EquityChart({ snapshots, base }: { snapshots: Snap[]; base: number }) {
  const [hover, setHover] = useState<number | null>(null);

  const geo = useMemo(() => {
    const pts = snapshots.length ? snapshots : [];
    const values = pts.map((p) => p.equity);
    const last = values.length ? values[values.length - 1] : base;
    const seriesMin = values.length ? Math.min(...values) : base;
    const seriesMax = values.length ? Math.max(...values) : base;
    const min = Math.min(base, seriesMin);
    const max = Math.max(base, seriesMax);
    const span = max - min || Math.max(1, base * 0.01);
    const lo = min - span * 0.15;
    const hi = max + span * 0.15;
    const innerW = W - PAD.left - PAD.right;
    const innerH = H - PAD.top - PAD.bottom;
    const x = (i: number) => PAD.left + (pts.length <= 1 ? innerW / 2 : (i / (pts.length - 1)) * innerW);
    const y = (v: number) => PAD.top + innerH - ((v - lo) / (hi - lo)) * innerH;
    const line = pts.map((p, i) => `${i === 0 ? "M" : "L"}${x(i).toFixed(1)},${y(p.equity).toFixed(1)}`).join(" ");
    const area = pts.length
      ? `${line} L${x(pts.length - 1).toFixed(1)},${(H - PAD.bottom).toFixed(1)} L${x(0).toFixed(1)},${(H - PAD.bottom).toFixed(1)} Z`
      : "";
    return { pts, last, seriesMin, seriesMax, x, y, line, area, up: last >= base, baseY: y(base) };
  }, [snapshots, base]);

  const color = geo.up ? "#34d399" : "#fb7185";
  const fillId = geo.up ? "eqFillUp" : "eqFillDown";

  if (!geo.pts.length) {
    return <div className="py-10 text-center text-xs text-slate-500">لا توجد لقطات بعد — شغّل دورة تداول.</div>;
  }

  return (
    <div className="relative">
      <svg
        viewBox={`0 0 ${W} ${H}`}
        className="w-full"
        style={{ direction: "ltr" }}
        onMouseLeave={() => setHover(null)}
        onMouseMove={(e) => {
          const box = (e.currentTarget as SVGSVGElement).getBoundingClientRect();
          const rel = ((e.clientX - box.left) / box.width) * W;
          const innerW = W - PAD.left - PAD.right;
          const ratio = Math.min(1, Math.max(0, (rel - PAD.left) / innerW));
          setHover(Math.round(ratio * (geo.pts.length - 1)));
        }}
      >
        <defs>
          <linearGradient id={fillId} x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor={color} stopOpacity="0.28" />
            <stop offset="100%" stopColor={color} stopOpacity="0.02" />
          </linearGradient>
        </defs>

        {/* خط رأس المال الابتدائي */}
        <line
          x1={PAD.left}
          x2={W - PAD.right}
          y1={geo.baseY}
          y2={geo.baseY}
          stroke="#94a3b8"
          strokeWidth="1"
          strokeDasharray="5 5"
          opacity="0.7"
        />
        <text x={W - PAD.right + 8} y={geo.baseY + 4} fill="#94a3b8" fontSize="11">
          رأس المال {fmtAxis(base)}
        </text>

        {/* التعبئة والخط */}
        <path d={geo.area} fill={`url(#${fillId})`} />
        <path d={geo.line} fill="none" stroke={color} strokeWidth="2" strokeLinejoin="round" strokeLinecap="round" />

        {/* محور رأسي: أعلى / رأس المال / أدنى */}
        {[geo.seriesMax, base, geo.seriesMin].map((v, i) => (
          <text key={`y${i}`} x={W - PAD.right + 8} y={geo.y(v) + 4} fill="#64748b" fontSize="10">
            {fmtAxis(v)}
          </text>
        ))}
        <line x1={W - PAD.right} x2={W - PAD.right} y1={PAD.top} y2={H - PAD.bottom} stroke="#1e293b" strokeWidth="1" />

        {/* محور أفقي: أول وآخر لقطة */}
        <text x={PAD.left} y={H - 10} fill="#64748b" fontSize="10">
          {fmtWhen(geo.pts[0].ts)}
        </text>
        <text x={W - PAD.right} y={H - 10} fill="#64748b" fontSize="10" textAnchor="end">
          {fmtWhen(geo.pts[geo.pts.length - 1].ts)}
        </text>
        <line x1={PAD.left} x2={W - PAD.right} y1={H - PAD.bottom} y2={H - PAD.bottom} stroke="#1e293b" strokeWidth="1" />

        {/* نقطة المرور */}
        {hover !== null && geo.pts[hover] && (
          <g>
            <line
              x1={geo.x(hover)}
              x2={geo.x(hover)}
              y1={PAD.top}
              y2={H - PAD.bottom}
              stroke="#475569"
              strokeWidth="1"
              strokeDasharray="3 3"
            />
            <circle cx={geo.x(hover)} cy={geo.y(geo.pts[hover].equity)} r="4" fill={color} stroke="#0b1220" strokeWidth="1.5" />
          </g>
        )}
      </svg>

      {hover !== null && geo.pts[hover] && (
        <div
          className="pointer-events-none absolute rounded-md border border-slate-700 bg-slate-900/95 px-2 py-1 text-[11px] text-slate-200 shadow-lg"
          style={{
            left: `${(geo.x(hover) / W) * 100}%`,
            top: 0,
            transform: "translateX(-50%)",
            whiteSpace: "nowrap",
          }}
        >
          <span className="tabular-nums">{fmtNum(geo.pts[hover].equity)}</span>
          <span className="mx-1 text-slate-500">·</span>
          <span className="text-slate-400">{fmtWhen(geo.pts[hover].ts)}</span>
        </div>
      )}
    </div>
  );
}
