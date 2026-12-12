"use client";

import { Fragment, useCallback, useEffect, useState } from "react";

import { ApiError, fmtMoney, fmtNum, fmtPct, get, post } from "@/lib/api";
import { getLang, t } from "@/lib/i18n";
import { Badge, Card, Empty, ErrorBox, Loading, Table } from "@/components/ui";

type Signal = {
  id: string;
  symbol: string;
  company_name: string;
  side: string;
  current_price: number;
  trend: string;
  opportunity_type: string;
  entry_price: number;
  stop_loss: number;
  targets: number[];
  risk_reward: number;
  confidence: number;
  quality_score: number;
  holding_period_days: number;
  reasons: string[];
  reasons_opposing: string[];
  invalidation: string | null;
  status: string;
  data_source: string;
  created_at: string;
  decision: { action: string; score: number; grade: string; components: Record<string, number>; weights: Record<string, number>; blockers: string[]; reason_ar: string } | null;
  risk: { verdict: string; approved_quantity: number; risk_amount: number; risk_pct_of_capital: number; checks: { code: string; name_ar: string; status: string; detail_ar: string }[]; reasons: string[] } | null;
};

const STATUS_TONE: Record<string, "green" | "red" | "amber" | "blue" | "slate"> = {
  executed: "green",
  rejected: "red",
  new: "blue",
  approved: "amber",
  expired: "slate",
};

export default function SignalsPage() {
  const text = t(getLang());
  const [signals, setSignals] = useState<Signal[] | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState<string | null>(null);
  const [open, setOpen] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const res = await get<{ signals: Signal[] }>("/api/signals");
      setSignals(res.signals);
    } catch (err) {
      setError(err instanceof ApiError ? String(err.detail) : "تعذّر تحميل الإشارات");
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  async function act(id: string, action: "approve" | "reject") {
    setBusy(id);
    setError("");
    try {
      if (action === "approve") await post(`/api/signals/${id}/approve`, { note: "موافقة من الواجهة" });
      else await post(`/api/signals/${id}/reject`, { note: "رفض من الواجهة" });
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? JSON.stringify(err.detail) : "تعذّر تنفيذ الإجراء");
    } finally {
      setBusy(null);
    }
  }

  if (!signals) return error ? <ErrorBox message={error} /> : <Loading />;

  return (
    <div className="space-y-3">
      {error && <ErrorBox message={error} />}
      {signals.length === 0 ? (
        <Empty text="لا توجد إشارات بعد. شغّل دورة تحليل من لوحة التحكم — ولن تُختلق إشارة إن لم تتحقق الشروط." />
      ) : (
        <Card title={`${text.signals} (${signals.length})`}>
          <Table head={[text.symbol, text.action, text.score, text.grade, text.verdict, "الحجم المعتمد", text.entry, text.stop, text.targets, text.rr, text.status, "إجراءات"]}>
            {signals.map((s) => (
              <Fragment key={s.id}>
                <tr className="cursor-pointer hover:bg-white/5" onClick={() => setOpen(open === s.id ? null : s.id)}>
                  <td>
                    <div className="font-medium">{s.symbol}</div>
                    <div className="text-[11px] text-slate-500">{s.company_name}</div>
                  </td>
                  <td>
                    <Badge tone={s.decision?.action === "BUY" ? "green" : s.decision?.action === "REJECT" ? "red" : "amber"}>
                      {s.decision?.action ?? "—"}
                    </Badge>
                  </td>
                  <td className="tabular-nums">{fmtNum(s.quality_score, 1)}</td>
                  <td>{s.decision?.grade ?? "—"}</td>
                  <td>
                    <Badge tone={s.risk?.verdict === "APPROVE" ? "green" : s.risk?.verdict === "RESIZE" ? "amber" : "red"}>
                      {s.risk?.verdict ?? "—"}
                    </Badge>
                  </td>
                  <td className="tabular-nums">{s.risk?.approved_quantity ? fmtNum(s.risk.approved_quantity, 0) : "—"}</td>
                  <td className="tabular-nums">{fmtNum(s.entry_price)}</td>
                  <td className="tabular-nums">{fmtNum(s.stop_loss)}</td>
                  <td className="tabular-nums">{s.targets.map((x) => fmtNum(x)).join(" / ")}</td>
                  <td className="tabular-nums">{fmtNum(s.risk_reward)}</td>
                  <td>
                    <Badge tone={STATUS_TONE[s.status] ?? "slate"}>{s.status}</Badge>
                  </td>
                  <td onClick={(e) => e.stopPropagation()}>
                    {s.status === "new" && s.risk?.verdict !== "REJECT" && (
                      <div className="flex gap-1">
                        <button className="btn-primary !px-2 !py-1 !text-xs" disabled={busy === s.id} onClick={() => act(s.id, "approve")}>
                          {text.approve}
                        </button>
                        <button className="btn-ghost !px-2 !py-1 !text-xs" disabled={busy === s.id} onClick={() => act(s.id, "reject")}>
                          {text.reject}
                        </button>
                      </div>
                    )}
                  </td>
                </tr>
                {open === s.id && (
                  <tr>
                    <td colSpan={12} className="bg-ink-900/60 !whitespace-normal">
                      <div className="grid gap-3 p-2 text-xs md:grid-cols-2">
                        <div>
                          <div className="mb-1 font-semibold text-slate-200">أسباب الإشارة</div>
                          <ul className="list-disc space-y-1 ps-4 text-slate-300">
                            {s.reasons.map((r, i) => (
                              <li key={i}>{r}</li>
                            ))}
                            {s.reasons.length === 0 && <li className="text-slate-500">—</li>}
                          </ul>
                          <div className="mb-1 mt-3 font-semibold text-slate-200">إشارات معارضة</div>
                          <ul className="list-disc space-y-1 ps-4 text-slate-400">
                            {s.reasons_opposing.map((r, i) => (
                              <li key={i}>{r}</li>
                            ))}
                            {s.reasons_opposing.length === 0 && <li className="text-slate-500">—</li>}
                          </ul>
                          <div className="mt-3 text-slate-400">نوع الفرصة: {s.opportunity_type} · الاتجاه: {s.trend} · مدة الاحتفاظ: {s.holding_period_days} يوم</div>
                          <div className="mt-1 text-slate-500">إلغاء القرار: {s.invalidation ?? "—"}</div>
                          <div className="mt-1 text-amber-300/80">مصدر البيانات: {s.data_source}</div>
                        </div>
                        <div>
                          <div className="mb-1 font-semibold text-slate-200">مكوّنات التقييم (قيمة × وزن)</div>
                          <div className="space-y-1">
                            {s.decision &&
                              Object.entries(s.decision.components).map(([k, v]) => (
                                <div key={k} className="flex items-center justify-between gap-2">
                                  <span className="text-slate-400">{k}</span>
                                  <span className="tabular-nums text-slate-200">
                                    {fmtNum(v, 1)} × {fmtPct((s.decision!.weights[k] ?? 0) * 100)}
                                  </span>
                                </div>
                              ))}
                          </div>
                          <div className="mt-2 text-slate-400">قرار التقييم: {s.decision?.reason_ar}</div>
                          <div className="mb-1 mt-3 font-semibold text-slate-200">فحوصات المخاطر</div>
                          <div className="max-h-48 space-y-1 overflow-y-auto pe-1">
                            {s.risk?.checks.map((c) => (
                              <div key={c.code} className="flex items-start gap-2">
                                <Badge tone={c.status === "pass" ? "green" : c.status === "resize" ? "amber" : c.status === "skip" ? "slate" : "red"}>
                                  {c.status}
                                </Badge>
                                <span className="text-slate-400">{c.name_ar}: {c.detail_ar}</span>
                              </div>
                            ))}
                          </div>
                          <div className="mt-2 text-slate-400">
                            مبلغ المخاطرة: {fmtMoney(s.risk?.risk_amount ?? 0)} ({fmtPct(s.risk?.risk_pct_of_capital ?? 0)} من رأس المال)
                          </div>
                        </div>
                      </div>
                    </td>
                  </tr>
                )}
              </Fragment>
            ))}
          </Table>
        </Card>
      )}
    </div>
  );
}
