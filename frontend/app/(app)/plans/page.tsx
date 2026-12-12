"use client";

import { useCallback, useEffect, useState } from "react";

import { ApiError, fmtMoney, get, post } from "@/lib/api";
import { Badge, Card, Empty, ErrorBox, Loading } from "@/components/ui";

type Plan = { code: string; name_ar: string; price_monthly: number; price_yearly: number; max_symbols: number; allows_signals: boolean; allows_paper_trading: boolean; allows_autonomous: boolean; allows_api_access: boolean; features: string[] };
type Sub = { plan_code: string; status: string; billing_cycle: string; current_period_end: string | null; plan: Plan | null; limits: Record<string, unknown>; billing_note_ar: string };

export default function PlansPage() {
  const [plans, setPlans] = useState<Plan[]>([]);
  const [sub, setSub] = useState<Sub | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState("");
  const [note, setNote] = useState("");

  const load = useCallback(async () => {
    try {
      const [p, s] = await Promise.all([get<{ plans: Plan[] }>("/api/plans"), get<Sub>("/api/subscription")]);
      setPlans(p.plans);
      setSub(s);
    } catch (err) {
      setError(err instanceof ApiError ? String(err.detail) : "تعذّر تحميل الخطط");
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  async function change(code: string) {
    setBusy(code);
    setError("");
    try {
      await post("/api/subscription/change", { plan_code: code, billing_cycle: "monthly" });
      setNote(`تم تسجيل الاشتراك على خطة ${code}. لا توجد بوابة دفع مربوطة بعد.`);
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? String(err.detail) : "تعذّر تغيير الخطة");
    } finally {
      setBusy("");
    }
  }

  if (!sub) return error ? <ErrorBox message={error} /> : <Loading />;

  return (
    <div className="space-y-3">
      {error && <ErrorBox message={error} />}
      {note && <div className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-3 py-2 text-xs text-emerald-200">{note}</div>}
      <Card title="اشتراكك الحالي">
        <div className="flex flex-wrap items-center gap-2 text-xs text-slate-300">
          <Badge tone="green">{sub.plan?.name_ar ?? sub.plan_code}</Badge>
          <Badge tone="slate">{sub.status}</Badge>
          <span>حد الأسهم: {String(sub.limits.max_symbols ?? "—")}</span>
          <span>· إشارات: {sub.plan?.allows_signals ? "متاح" : "غير متاح"}</span>
          <span>· تداول ورقي: {sub.plan?.allows_paper_trading ? "متاح" : "غير متاح"}</span>
          <span>· تداول آلي: {sub.plan?.allows_autonomous ? "متاح" : "غير متاح"}</span>
        </div>
        <p className="mt-2 text-[11px] leading-5 text-slate-500">{sub.billing_note_ar}</p>
      </Card>

      {plans.length === 0 ? (
        <Empty text="لا توجد خطط." />
      ) : (
        <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
          {plans.map((p) => (
            <Card key={p.code} title={p.name_ar} action={p.code === sub.plan_code ? <Badge tone="green">الحالية</Badge> : undefined}>
              <div className="text-2xl font-semibold text-slate-100">{fmtMoney(p.price_monthly)}<span className="text-xs text-slate-400"> / شهريًا</span></div>
              <div className="text-[11px] text-slate-500">سنويًا: {fmtMoney(p.price_yearly)}</div>
              <ul className="mt-2 list-disc space-y-1 ps-4 text-[11px] leading-5 text-slate-400">
                {p.features.map((f) => (
                  <li key={f}>{f}</li>
                ))}
              </ul>
              <button className="btn-ghost mt-3 w-full" disabled={busy === p.code || p.code === sub.plan_code} onClick={() => change(p.code)}>
                {p.code === sub.plan_code ? "مُشترك" : "تغيير إلى هذه الخطة"}
              </button>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
