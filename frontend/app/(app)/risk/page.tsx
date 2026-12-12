"use client";

import { useCallback, useEffect, useState } from "react";

import { ApiError, get, post, put } from "@/lib/api";
import { getLang, t } from "@/lib/i18n";
import { Badge, Card, ErrorBox, Loading } from "@/components/ui";

type Profile = {
  capital_allocated: number;
  max_risk_per_trade_pct: number;
  max_daily_loss_pct: number;
  max_weekly_loss_pct: number;
  max_drawdown_pct: number;
  max_open_positions: number;
  max_single_stock_pct: number;
  max_sector_pct: number;
  max_portfolio_risk_pct: number;
  max_correlation: number;
  min_daily_value: number;
  max_slippage_bps: number;
  max_gap_pct: number;
  commission_bps: number;
  trading_mode: string;
  auto_trading_enabled: boolean;
  kill_switch: boolean;
  kill_switch_reason: string | null;
};

const FIELDS: { key: keyof Profile; label: string; step?: string }[] = [
  { key: "capital_allocated", label: "رأس المال المخصص للتداول (ر.س)" },
  { key: "max_risk_per_trade_pct", label: "أقصى مخاطرة للصفقة (%)", step: "0.1" },
  { key: "max_daily_loss_pct", label: "أقصى خسارة يومية (%)", step: "0.1" },
  { key: "max_weekly_loss_pct", label: "أقصى خسارة أسبوعية (%)", step: "0.1" },
  { key: "max_drawdown_pct", label: "أقصى تراجع للمحفظة (%)", step: "0.1" },
  { key: "max_open_positions", label: "الحد الأقصى للصفقات المفتوحة" },
  { key: "max_single_stock_pct", label: "الحد الأقصى للتركيز في سهم (%)", step: "0.1" },
  { key: "max_sector_pct", label: "الحد الأقصى للتركيز في قطاع (%)", step: "0.1" },
  { key: "max_portfolio_risk_pct", label: "أقصى مخاطرة إجمالية للمحفظة (%)", step: "0.1" },
  { key: "max_correlation", label: "أقصى ارتباط مسموح", step: "0.05" },
  { key: "min_daily_value", label: "أدنى سيولة يومية (ر.س)" },
  { key: "max_slippage_bps", label: "أقصى انزلاق مسموح (نقطة أساس)" },
  { key: "max_gap_pct", label: "أقصى تقلب/فجوة يومية (%)", step: "0.1" },
  { key: "commission_bps", label: "العمولة المفترضة (نقطة أساس)", step: "0.1" },
];

export default function RiskPage() {
  const text = t(getLang());
  const [profile, setProfile] = useState<Profile | null>(null);
  const [form, setForm] = useState<Record<string, number | string | boolean>>({});
  const [error, setError] = useState("");
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    try {
      const p = await get<Profile>("/api/risk-profile");
      setProfile(p);
      setForm(p as unknown as Record<string, number | string | boolean>);
    } catch (err) {
      setError(err instanceof ApiError ? String(err.detail) : "تعذّر تحميل ملف المخاطر");
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  async function save() {
    setBusy(true);
    setError("");
    setNote("");
    const payload: Record<string, unknown> = {};
    for (const f of FIELDS) payload[f.key] = Number(form[f.key as string]);
    payload.trading_mode = form.trading_mode;
    try {
      const p = await put<Profile>("/api/risk-profile", payload);
      setProfile(p);
      setNote("تم حفظ ملف المخاطر. القيم الجديدة تُطبَّق من الدورة التالية.");
    } catch (err) {
      setError(err instanceof ApiError ? JSON.stringify(err.detail) : "تعذّر الحفظ");
    } finally {
      setBusy(false);
    }
  }

  async function toggleKill() {
    setBusy(true);
    try {
      const p = await post<Profile>("/api/risk-profile/kill-switch", { enabled: !profile?.kill_switch, reason: "من الواجهة" });
      setProfile(p);
      setForm(p as unknown as Record<string, number | string | boolean>);
      setNote(p.kill_switch ? "تم تفعيل إيقاف الطوارئ وإيقاف التداول الآلي." : "تم إلغاء إيقاف الطوارئ.");
    } catch (err) {
      setError(err instanceof ApiError ? String(err.detail) : "تعذّر تغيير مفتاح الطوارئ");
    } finally {
      setBusy(false);
    }
  }

  if (!profile) return error ? <ErrorBox message={error} /> : <Loading />;

  return (
    <div className="space-y-3">
      {error && <ErrorBox message={error} />}
      {note && <div className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-3 py-2 text-xs text-emerald-200">{note}</div>}

      <Card
        title={text.riskStatus}
        action={
          <div className="flex items-center gap-2">
            <Badge tone={profile.kill_switch ? "red" : "green"}>{text.killSwitch}: {profile.kill_switch ? "مفعّل" : "غير مفعّل"}</Badge>
            <button className={profile.kill_switch ? "btn-ghost" : "btn-danger"} onClick={toggleKill} disabled={busy}>
              {profile.kill_switch ? "إلغاء إيقاف الطوارئ" : text.killSwitch}
            </button>
          </div>
        }
      >
        <div className="grid gap-3 md:grid-cols-2">
          <div>
            <label className="label" htmlFor="mode">{text.tradingMode}</label>
            <select
              id="mode"
              className="input"
              value={String(form.trading_mode ?? "analysis")}
              onChange={(e) => setForm({ ...form, trading_mode: e.target.value })}
            >
              <option value="analysis">{text.analysis}</option>
              <option value="approval">{text.approval}</option>
              <option value="autonomous">{text.autonomous} (يتطلب خطة مؤهلة)</option>
            </select>
            <p className="mt-2 text-[11px] leading-5 text-slate-500">
              في وضع التداول الآلي تُنفَّذ الأوامر ورقيًا فقط بعد اجتياز محرك المخاطر. لا يوجد مسار لتجاوزه.
            </p>
          </div>
          <div className="rounded-lg border border-white/10 bg-white/5 p-3 text-[11px] leading-6 text-slate-400">
            مفتاح الطوارئ يوقف التداول الآلي فورًا ويمنع أي أمر جديد، ويُسجَّل في سجل التدقيق.
            {profile.kill_switch_reason ? ` السبب المسجل: ${profile.kill_switch_reason}` : ""}
          </div>
        </div>
      </Card>

      <Card title="حدود المخاطر المستقلة" action={<button className="btn-primary" onClick={save} disabled={busy}>{text.save}</button>}>
        <div className="grid gap-3 md:grid-cols-3">
          {FIELDS.map((f) => (
            <div key={f.key}>
              <label className="label" htmlFor={String(f.key)}>{f.label}</label>
              <input
                id={String(f.key)}
                className="input tabular-nums"
                type="number"
                step={f.step ?? "1"}
                value={String(form[f.key] ?? "")}
                onChange={(e) => setForm({ ...form, [f.key]: e.target.value })}
              />
            </div>
          ))}
        </div>
      </Card>
    </div>
  );
}
