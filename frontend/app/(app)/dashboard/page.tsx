"use client";

import { useCallback, useEffect, useState } from "react";

import { ApiError, fmtMoney, fmtNum, fmtPct, get, post } from "@/lib/api";
import { getLang, t } from "@/lib/i18n";
import { Badge, Card, Empty, ErrorBox, Loading, Progress, Stat, Table } from "@/components/ui";

type Dashboard = {
  portfolio: Record<string, number>;
  risk_status: Record<string, number | string | boolean | null>;
  performance_30d: Record<string, number | string | null>;
  recent_orders: { id: string; symbol: string; side: string; quantity: number; status: string; avg_fill_price: number; created_at: string }[];
  is_paper: boolean;
};

type Overview = {
  regime_ar: string;
  index_proxy_change_pct: number;
  breadth: number;
  best_sectors: [string, number][];
  most_active: { symbol: string; name_ar: string; price: number; change_pct: number; volume: number }[];
};

export default function DashboardPage() {
  const text = t(getLang());
  const [data, setData] = useState<Dashboard | null>(null);
  const [overview, setOverview] = useState<Overview | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState("");

  const load = useCallback(async () => {
    try {
      const [d, o] = await Promise.all([get<Dashboard>("/api/dashboard"), get<Overview>("/api/market/overview")]);
      setData(d);
      setOverview(o);
    } catch (err) {
      setError(err instanceof ApiError ? String(err.detail) : "تعذّر تحميل اللوحة");
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  async function runCycle() {
    setBusy(true);
    setNote("");
    setError("");
    try {
      const res = await post<{ summary: { signals: number; executed: number; rejected: number; wait: number; scanned: number } }>("/api/cycles/run");
      setNote(
        `فُحص ${res.summary.scanned} سهمًا — ${res.summary.signals} إشارة، ${res.summary.executed} تنفيذ ورقي، ${res.summary.rejected} مرفوضة، ${res.summary.wait} انتظار.`
      );
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? String(err.detail) : "تعذّر تشغيل الدورة");
    } finally {
      setBusy(false);
    }
  }

  if (!data) return error ? <ErrorBox message={error} /> : <Loading />;
  const p = data.portfolio;
  const r = data.risk_status;
  const perf = data.performance_30d;
  const dailyPnl = Number(r.daily_pnl_pct ?? 0);

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <Badge tone="amber">MOCK · {text.paper}</Badge>
          <Badge tone={r.kill_switch ? "red" : "green"}>
            {text.killSwitch}: {r.kill_switch ? "مفعّل" : "غير مفعّل"}
          </Badge>
          <Badge tone={r.auto_trading_enabled ? "green" : "slate"}>
            {text.tradingMode}: {String(r.trading_mode)}
          </Badge>
        </div>
        <button className="btn-primary" onClick={runCycle} disabled={busy}>
          {busy ? text.running : text.runCycle}
        </button>
      </div>
      {note && <div className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-3 py-2 text-xs text-emerald-200">{note}</div>}
      {error && <ErrorBox message={error} />}

      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        <Stat label={text.equity} value={fmtMoney(p.equity)} hint={`${text.cash}: ${fmtMoney(p.cash)}`} />
        <Stat label={text.marketValue} value={fmtMoney(p.market_value)} hint={`${text.exposure}: ${fmtPct(p.exposure_pct)}`} />
        <Stat
          label={text.unrealized}
          value={fmtMoney(p.unrealized_pnl)}
          tone={p.unrealized_pnl >= 0 ? "gain" : "loss"}
          hint={`${text.realizedToday}: ${fmtMoney(p.realized_pnl_today)}`}
        />
        <Stat
          label={text.openPositions}
          value={fmtNum(p.open_positions_count, 0)}
          hint={`${text.drawdown}: ${fmtPct(p.drawdown_pct)}`}
        />
      </div>

      <div className="grid gap-3 lg:grid-cols-3">
        <Card title={text.riskStatus}>
          <div className="space-y-2 text-xs text-slate-300">
            <div className="flex items-center justify-between">
              <span>{text.drawdown}</span>
              <span className="tabular-nums">{fmtPct(Number(r.drawdown_pct ?? 0))}</span>
            </div>
            <Progress value={Number(r.drawdown_pct ?? 0)} max={Number(r.max_drawdown_pct ?? 15)} />
            <div className="flex items-center justify-between pt-1">
              <span>خسارة اليوم</span>
              <span className={`tabular-nums ${dailyPnl < 0 ? "text-rose-300" : "text-emerald-300"}`}>{fmtPct(dailyPnl)}</span>
            </div>
            <Progress value={Math.max(0, -dailyPnl)} max={Number(r.max_daily_loss_pct ?? 3)} tone="rose" />
            <div className="flex items-center justify-between pt-1">
              <span>مخاطرة المراكز المفتوحة</span>
              <span className="tabular-nums">{fmtMoney(p.open_risk_amount)}</span>
            </div>
          </div>
        </Card>

        <Card title="حالة السوق (مؤشر بديل)">
          {overview ? (
            <div className="space-y-2 text-xs text-slate-300">
              <div className="flex items-center justify-between">
                <span>{overview.regime_ar}</span>
                <Badge tone={overview.index_proxy_change_pct >= 0 ? "green" : "red"}>
                  {fmtPct(overview.index_proxy_change_pct)}
                </Badge>
              </div>
              <div className="text-slate-400">نسبة الأسهم الصاعدة: {fmtPct(overview.breadth * 100)}</div>
              <div className="pt-1 text-[11px] text-slate-500">أفضل القطاعات: {overview.best_sectors.map(([s, v]) => `${s} ${fmtPct(v)}`).join(" · ")}</div>
            </div>
          ) : (
            <Loading />
          )}
        </Card>

        <Card title={`${text.performance} (30 يوم)`}>
          <div className="grid grid-cols-2 gap-2 text-xs text-slate-300">
            <div>{text.winRate}: <span className="tabular-nums">{fmtPct(Number(perf.win_rate_pct ?? 0))}</span></div>
            <div>{text.profitFactor}: <span className="tabular-nums">{fmtNum(Number(perf.profit_factor ?? 0))}</span></div>
            <div>{text.expectancy}: <span className="tabular-nums">{fmtMoney(Number(perf.expectancy ?? 0))}</span></div>
            <div>{text.maxDD}: <span className="tabular-nums">{fmtPct(Number(perf.max_drawdown_pct ?? 0))}</span></div>
            <div>صفقات: <span className="tabular-nums">{fmtNum(Number(perf.trades ?? 0), 0)}</span></div>
            <div>{text.sharpe}: <span className="tabular-nums">{perf.sharpe === null ? "—" : fmtNum(Number(perf.sharpe))}</span></div>
          </div>
          <p className="mt-3 text-[11px] leading-5 text-slate-500">{String(perf.note_ar ?? "")}</p>
        </Card>
      </div>

      <Card title={text.orders}>
        {data.recent_orders.length === 0 ? (
          <Empty text={text.noData} />
        ) : (
          <Table head={[text.symbol, "الاتجاه", "الكمية", "متوسط التنفيذ", text.status, "الوقت"]}>
            {data.recent_orders.map((o) => (
              <tr key={o.id}>
                <td className="font-medium">{o.symbol}</td>
                <td>
                  <Badge tone={o.side === "BUY" ? "green" : "red"}>{o.side}</Badge>
                </td>
                <td className="tabular-nums">{o.quantity}</td>
                <td className="tabular-nums">{fmtNum(o.avg_fill_price)}</td>
                <td>{o.status}</td>
                <td className="text-slate-400">{new Date(o.created_at).toLocaleString("ar-EG")}</td>
              </tr>
            ))}
          </Table>
        )}
      </Card>
    </div>
  );
}
