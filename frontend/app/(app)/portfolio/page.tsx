"use client";

import { useCallback, useEffect, useState } from "react";

import { ApiError, fmtMoney, fmtNum, fmtPct, get, post } from "@/lib/api";
import { getLang, t } from "@/lib/i18n";
import { Badge, Card, Empty, ErrorBox, Loading, Sparkline, Stat, Table } from "@/components/ui";
import EquityChart from "@/components/EquityChart";

type Position = { id: string; symbol: string; sector: string; quantity: number; avg_price: number; market_price: number; unrealized_pnl: number; stop_price: number | null; target_price: number | null };
type Portfolio = { capital_allocated: number; equity: number; cash: number; market_value: number; unrealized_pnl: number; realized_pnl_today: number; exposure_pct: number; drawdown_pct: number; open_positions: Position[]; open_positions_count: number; is_paper: boolean };
type Metrics = Record<string, number | string | null>;
type Trade = { id: string; symbol: string; quantity: number; entry_price: number; exit_price: number; pnl: number; pnl_pct: number; closed_at: string; exit_reason: string | null };

export default function PortfolioPage() {
  const text = t(getLang());
  const [pf, setPf] = useState<Portfolio | null>(null);
  const [metrics, setMetrics] = useState<Metrics | null>(null);
  const [trades, setTrades] = useState<Trade[]>([]);
  const [snaps, setSnaps] = useState<{ ts: string; equity: number }[]>([]);
  const [conc, setConc] = useState<{ by_sector_pct: Record<string, number>; largest_position_pct: number } | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState("");

  const load = useCallback(async () => {
    try {
      const [p, m, tr, s, pos] = await Promise.all([
        get<Portfolio>("/api/portfolio"),
        get<{ metrics: Metrics }>("/api/portfolio/performance"),
        get<{ trades: Trade[] }>("/api/portfolio/trades"),
        get<{ snapshots: { ts: string; equity: number }[] }>("/api/portfolio/snapshots"),
        get<{ concentration: { by_sector_pct: Record<string, number>; largest_position_pct: number } }>("/api/portfolio/positions"),
      ]);
      setPf(p);
      setMetrics(m.metrics);
      setTrades(tr.trades);
      setSnaps(s.snapshots);
      setConc(pos.concentration);
    } catch (err) {
      setError(err instanceof ApiError ? String(err.detail) : "تعذّر تحميل المحفظة");
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  async function close(symbol: string) {
    setBusy(symbol);
    setError("");
    try {
      await post(`/api/portfolio/positions/${symbol}/close?reason=إغلاق%20من%20الواجهة`);
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? String(err.detail) : "تعذّر إغلاق المركز");
    } finally {
      setBusy("");
    }
  }

  if (!pf) return error ? <ErrorBox message={error} /> : <Loading />;

  return (
    <div className="space-y-3">
      {error && <ErrorBox message={error} />}
      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        <Stat label={text.equity} value={fmtMoney(pf.equity)} hint={text.paper} />
        <Stat label={text.cash} value={fmtMoney(pf.cash)} />
        <Stat label={text.marketValue} value={fmtMoney(pf.market_value)} hint={`${text.exposure} ${fmtPct(pf.exposure_pct)}`} />
        <Stat label={text.unrealized} value={fmtMoney(pf.unrealized_pnl)} tone={pf.unrealized_pnl >= 0 ? "gain" : "loss"} />
      </div>

      <Card title="منحنى حقوق الملكية (لقطات)">
        <EquityChart snapshots={snaps} base={pf.capital_allocated} />
        <div className="mt-1 text-[11px] text-slate-500">عدد اللقطات: {snaps.length} — تُسجَّل في كل دورة تداول.</div>
      </Card>

      <Card title={`${text.positions} (${pf.open_positions_count})`}>
        {pf.open_positions.length === 0 ? (
          <Empty text="لا توجد مراكز مفتوحة." />
        ) : (
          <Table head={[text.symbol, "القطاع", "الكمية", "متوسط التكلفة", "السعر الحالي", text.unrealized, text.stop, "الهدف", ""]}>
            {pf.open_positions.map((p) => (
              <tr key={p.id}>
                <td className="font-medium">{p.symbol}</td>
                <td className="text-slate-400">{p.sector}</td>
                <td className="tabular-nums">{p.quantity}</td>
                <td className="tabular-nums">{fmtNum(p.avg_price)}</td>
                <td className="tabular-nums">{fmtNum(p.market_price)}</td>
                <td className={`tabular-nums ${p.unrealized_pnl >= 0 ? "text-emerald-400" : "text-rose-400"}`}>{fmtMoney(p.unrealized_pnl)}</td>
                <td className="tabular-nums">{p.stop_price ? fmtNum(p.stop_price) : "—"}</td>
                <td className="tabular-nums">{p.target_price ? fmtNum(p.target_price) : "—"}</td>
                <td>
                  <button className="btn-ghost !px-2 !py-1 !text-xs" disabled={busy === p.symbol} onClick={() => close(p.symbol)}>
                    {text.closePosition}
                  </button>
                </td>
              </tr>
            ))}
          </Table>
        )}
        {conc && (
          <div className="mt-2 flex flex-wrap gap-2 text-[11px] text-slate-400">
            {Object.entries(conc.by_sector_pct).map(([sector, pct]) => (
              <Badge key={sector} tone="blue">
                {sector}: {fmtPct(pct)}
              </Badge>
            ))}
            <Badge tone="slate">أكبر مركز: {fmtPct(conc.largest_position_pct)}</Badge>
          </div>
        )}
      </Card>

      <div className="grid gap-3 lg:grid-cols-2">
        <Card title={text.performance}>
          {metrics ? (
            <div className="grid grid-cols-2 gap-2 text-xs text-slate-300">
              <div>{text.winRate}: <span className="tabular-nums">{fmtPct(Number(metrics.win_rate_pct ?? 0))}</span></div>
              <div>{text.profitFactor}: <span className="tabular-nums">{fmtNum(Number(metrics.profit_factor ?? 0))}</span></div>
              <div>{text.expectancy}: <span className="tabular-nums">{fmtMoney(Number(metrics.expectancy ?? 0))}</span></div>
              <div>{text.maxDD}: <span className="tabular-nums">{fmtPct(Number(metrics.max_drawdown_pct ?? 0))}</span></div>
              <div>صافي الربح: <span className="tabular-nums">{fmtMoney(Number(metrics.net_pnl ?? 0))}</span></div>
              <div>الرسوم: <span className="tabular-nums">{fmtMoney(Number(metrics.total_fees ?? 0))}</span></div>
              <div>متوسط الانزلاق: <span className="tabular-nums">{fmtNum(Number(metrics.avg_slippage_bps ?? 0))} نقطة أساس</span></div>
              <div>صفقات: <span className="tabular-nums">{fmtNum(Number(metrics.trades ?? 0), 0)}</span></div>
              <p className="col-span-2 mt-1 text-[11px] leading-5 text-slate-500">{String(metrics.note_ar ?? "")}</p>
            </div>
          ) : (
            <Loading />
          )}
        </Card>

        <Card title={text.trades}>
          {trades.length === 0 ? (
            <Empty text="لا توجد صفقات مغلقة بعد." />
          ) : (
            <Table head={[text.symbol, "الكمية", "الدخول", "الخروج", "الربح", "%", "سبب الخروج"]}>
              {trades.slice(0, 10).map((tr) => (
                <tr key={tr.id}>
                  <td className="font-medium">{tr.symbol}</td>
                  <td className="tabular-nums">{tr.quantity}</td>
                  <td className="tabular-nums">{fmtNum(tr.entry_price)}</td>
                  <td className="tabular-nums">{fmtNum(tr.exit_price)}</td>
                  <td className={`tabular-nums ${tr.pnl >= 0 ? "text-emerald-400" : "text-rose-400"}`}>{fmtMoney(tr.pnl)}</td>
                  <td className="tabular-nums">{fmtPct(tr.pnl_pct)}</td>
                  <td className="text-slate-400">{tr.exit_reason ?? "—"}</td>
                </tr>
              ))}
            </Table>
          )}
        </Card>
      </div>
    </div>
  );
}
