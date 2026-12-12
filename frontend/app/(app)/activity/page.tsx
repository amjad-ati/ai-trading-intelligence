"use client";

import { useCallback, useEffect, useState } from "react";

import { ApiError, get } from "@/lib/api";
import { Badge, Card, Empty, ErrorBox, Loading } from "@/components/ui";

type Activity = {
  id: string;
  cycle_id: string;
  agent_code: string;
  status: string;
  duration_ms: number;
  rationale_ar: string | null;
  output: {
    score?: number;
    metrics?: Record<string, unknown>;
    reasons?: string[];
    opposing?: string[];
    blockers?: string[];
    data_sources?: { name_ar?: string; code?: string; is_synthetic?: boolean }[];
  };
  at: string;
};

const AGENT_NAMES: Record<string, string> = {
  market_intelligence: "وكيل ذكاء السوق",
  technical: "وكيل التحليل الفني",
  fundamental: "وكيل التحليل الأساسي",
  news_sentiment: "وكيل الأخبار والمعنويات",
  opportunity_scanner: "وكيل اكتشاف الفرص",
  trading_decision: "وكيل قرار التداول",
  risk_management: "وكيل إدارة المخاطر",
  execution: "وكيل التنفيذ",
};

export default function ActivityPage() {
  const [rows, setRows] = useState<Activity[] | null>(null);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    try {
      const res = await get<{ activity: Activity[] }>("/api/agents/activity?limit=80");
      setRows(res.activity);
    } catch (err) {
      setError(err instanceof ApiError ? String(err.detail) : "تعذّر تحميل سجل النشاط");
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  if (!rows) return error ? <ErrorBox message={error} /> : <Loading />;

  return (
    <div className="space-y-3">
      {error && <ErrorBox message={error} />}
      <Card title="سجل نشاط الوكلاء — ماذا فعل النظام ولماذا">
        {rows.length === 0 ? (
          <Empty text="لا يوجد نشاط بعد. شغّل دورة تحليل." />
        ) : (
          <div className="space-y-2">
            {rows.map((r) => (
              <details key={r.id} className="rounded-lg border border-white/10 bg-ink-900/40 p-3">
                <summary className="flex cursor-pointer flex-wrap items-center gap-2 text-xs">
                  <Badge tone="violet">{AGENT_NAMES[r.agent_code] ?? r.agent_code}</Badge>
                  <Badge tone={r.status === "ok" ? "green" : r.status === "skipped" ? "amber" : "red"}>{r.status}</Badge>
                  {typeof r.output?.score === "number" && <span className="text-slate-400">درجة: {r.output.score}</span>}
                  <span className="text-slate-500">{r.duration_ms} ms</span>
                  <span className="text-slate-500">{new Date(r.at).toLocaleString("ar-EG")}</span>
                </summary>
                <div className="mt-2 space-y-2 text-xs text-slate-300">
                  {r.rationale_ar && <p className="leading-6 text-slate-200">{r.rationale_ar}</p>}
                  {!!r.output?.reasons?.length && (
                    <div>
                      <span className="text-slate-400">أسباب داعمة: </span>
                      {r.output.reasons.join(" · ")}
                    </div>
                  )}
                  {!!r.output?.opposing?.length && (
                    <div className="text-slate-400">
                      <span>إشارات معارضة: </span>
                      {r.output.opposing.join(" · ")}
                    </div>
                  )}
                  {!!r.output?.blockers?.length && (
                    <div className="text-rose-300">
                      <span>موانع: </span>
                      {r.output.blockers.join(" · ")}
                    </div>
                  )}
                  {r.output?.metrics && (
                    <pre className="max-h-64 overflow-auto rounded bg-black/40 p-2 text-[10px] leading-5 text-slate-400" dir="ltr">
                      {JSON.stringify(r.output.metrics, null, 2)}
                    </pre>
                  )}
                  {!!r.output?.data_sources?.length && (
                    <div className="text-[11px] text-amber-300/80">
                      المصادر: {r.output.data_sources.map((d) => `${d.name_ar ?? d.code}${d.is_synthetic ? " (SYNTHETIC)" : ""}`).join(" · ")}
                    </div>
                  )}
                </div>
              </details>
            ))}
          </div>
        )}
      </Card>
      <p className="text-[11px] leading-5 text-slate-500">
        كل صف هنا هو تشغيل وكيل داخل دورة تداول، ويحتوي مخرجاته والمصادر التي استند إليها — وهو أساس سجل الحوكمة المطلوب.
      </p>
    </div>
  );
}
