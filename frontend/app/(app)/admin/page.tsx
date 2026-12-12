"use client";

import { useCallback, useEffect, useState } from "react";

import { ApiError, fmtMoney, fmtNum, get, patch, post, put } from "@/lib/api";
import { Badge, Card, Empty, ErrorBox, Loading, Table } from "@/components/ui";
import { normalizeNumber } from "@/components/NumberInput";

type Overview = {
  users: number;
  active_subscriptions: number;
  mrr_estimate_sar: number;
  orders: number;
  trades: number;
  signals: number;
  cycles: number;
  platform_auto_trading_enabled: boolean;
  live_trading_enabled: boolean;
  agents: { code: string; name_ar: string }[];
  revenue_note_ar: string;
};
type AdminUser = { id: string; email: string; full_name: string; role: string; is_active: boolean; kyc_status: string; plan_code: string | null; last_login_at: string | null };
type Plan = { code: string; name_ar: string; price_monthly: number; price_yearly: number; max_symbols: number; allows_autonomous: boolean; is_active: boolean };
type AuditEntry = { id: number; ts: string; actor: string; action: string; entity: string; entity_id: string | null };
type Strategy = { id?: string; name?: string; weights: Record<string, number>; thresholds: Record<string, number>; version?: number };

const TABS = ["overview", "users", "plans", "settings", "strategy", "audit"] as const;
type Tab = (typeof TABS)[number];
const TAB_LABELS: Record<Tab, string> = {
  overview: "نظرة عامة",
  users: "المستخدمون",
  plans: "الخطط والأسعار",
  settings: "إعدادات المنصة",
  strategy: "أوزان القرار",
  audit: "سجل التدقيق",
};

export default function AdminPage() {
  const [tab, setTab] = useState<Tab>("overview");
  const [overview, setOverview] = useState<Overview | null>(null);
  const [users, setUsers] = useState<AdminUser[]>([]);
  const [plans, setPlans] = useState<Plan[]>([]);
  const [audit, setAudit] = useState<AuditEntry[]>([]);
  const [strategy, setStrategy] = useState<Strategy | null>(null);
  const [settings, setSettings] = useState<{ platform_auto_trading_enabled: boolean; live_trading_enabled: boolean; data_provider: string } | null>(null);
  const [error, setError] = useState("");
  const [note, setNote] = useState("");

  const load = useCallback(async () => {
    try {
      const [o, u, p, a, s, st] = await Promise.all([
        get<Overview>("/api/admin/overview"),
        get<{ users: AdminUser[] }>("/api/admin/users"),
        get<{ plans: Plan[] }>("/api/admin/plans"),
        get<{ entries: AuditEntry[] }>("/api/admin/audit?limit=80"),
        get<{ platform_auto_trading_enabled: boolean; live_trading_enabled: boolean; data_provider: string }>("/api/admin/settings"),
        get<Strategy>("/api/admin/strategy"),
      ]);
      setOverview(o);
      setUsers(u.users);
      setPlans(p.plans);
      setAudit(a.entries);
      setSettings(s);
      setStrategy(st);
    } catch (err) {
      setError(err instanceof ApiError ? String(err.detail) : "تعذّر تحميل لوحة الإدارة (تحتاج صلاحية مدير)");
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  async function togglePlatform(auto: boolean) {
    try {
      await post(`/api/admin/kill-switch?enabled=${auto ? "false" : "true"}&reason=من%20لوحة%20الإدارة`);
      setNote(auto ? "تم تشغيل التداول الآلي على مستوى المنصة." : "تم إيقاف التداول الآلي على مستوى المنصة.");
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? String(err.detail) : "تعذّر تغيير الإعداد");
    }
  }

  async function setRole(id: string, role: string) {
    try {
      await patch(`/api/admin/users/${id}`, { role });
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? String(err.detail) : "تعذّر تغيير الصلاحية");
    }
  }

  async function updatePrice(code: string, price: number) {
    try {
      await put(`/api/admin/plans/${code}`, { price_monthly: price });
      setNote(`تم تحديث سعر خطة ${code}.`);
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? String(err.detail) : "تعذّر تحديث السعر");
    }
  }

  async function saveWeights() {
    if (!strategy) return;
    try {
      const res = await put<{ version: number; weights: Record<string, number> }>("/api/admin/strategy", {
        weights: strategy.weights,
        thresholds: strategy.thresholds,
      });
      setNote(`تم حفظ الأوزان — الإصدار ${res.version}.`);
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? JSON.stringify(err.detail) : "تعذّر حفظ الأوزان");
    }
  }

  if (error && !overview) return <ErrorBox message={error} />;
  if (!overview) return <Loading />;

  return (
    <div className="space-y-3">
      {error && <ErrorBox message={error} />}
      {note && <div className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-3 py-2 text-xs text-emerald-200">{note}</div>}
      <div className="flex flex-wrap gap-1">
        {TABS.map((tb) => (
          <button key={tb} className={tab === tb ? "btn-primary !py-1 !text-xs" : "btn-ghost !py-1 !text-xs"} onClick={() => setTab(tb)}>
            {TAB_LABELS[tb]}
          </button>
        ))}
      </div>

      {tab === "overview" && (
        <div className="space-y-3">
          <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
            <div className="card"><div className="text-xs text-slate-400">المستخدمون</div><div className="stat-value">{overview.users}</div></div>
            <div className="card"><div className="text-xs text-slate-400">اشتراكات نشطة</div><div className="stat-value">{overview.active_subscriptions}</div></div>
            <div className="card"><div className="text-xs text-slate-400">إيراد شهري تقديري</div><div className="stat-value">{fmtMoney(overview.mrr_estimate_sar)}</div></div>
            <div className="card"><div className="text-xs text-slate-400">دورات / أوامر</div><div className="stat-value">{overview.cycles} / {overview.orders}</div></div>
          </div>
          <Card title="حالة المنصة">
            <div className="flex flex-wrap items-center gap-2 text-xs">
              <Badge tone={overview.platform_auto_trading_enabled ? "green" : "red"}>
                التداول الآلي على مستوى المنصة: {overview.platform_auto_trading_enabled ? "مفعّل" : "موقوف"}
              </Badge>
              <Badge tone="amber">التداول الحقيقي: {overview.live_trading_enabled ? "مفعّل" : "مقفول (لا مسار لتفعيله)"}</Badge>
              <button className={overview.platform_auto_trading_enabled ? "btn-danger !py-1 !text-xs" : "btn-primary !py-1 !text-xs"} onClick={() => togglePlatform(overview.platform_auto_trading_enabled)}>
                {overview.platform_auto_trading_enabled ? "إيقاف التداول الآلي للمنصة" : "تشغيل التداول الآلي للمنصة"}
              </button>
            </div>
            <p className="mt-2 text-[11px] text-slate-500">{overview.revenue_note_ar}</p>
          </Card>
          <Card title="الوكلاء">
            <div className="flex flex-wrap gap-2">
              {overview.agents.map((a) => (
                <Badge key={a.code} tone="violet">{a.name_ar}</Badge>
              ))}
            </div>
          </Card>
        </div>
      )}

      {tab === "users" && (
        <Card title="المستخدمون والصلاحيات">
          <Table head={["البريد", "الاسم", "الدور", "الخطة", "KYC", "آخر دخول", "تغيير الدور"]}>
            {users.map((u) => (
              <tr key={u.id}>
                <td>{u.email}</td>
                <td className="text-slate-400">{u.full_name}</td>
                <td><Badge tone={u.role === "admin" ? "violet" : u.role === "trader" ? "green" : "slate"}>{u.role}</Badge></td>
                <td>{u.plan_code ?? "—"}</td>
                <td className="text-slate-400">{u.kyc_status}</td>
                <td className="text-slate-500">{u.last_login_at ? new Date(u.last_login_at).toLocaleString("ar-EG") : "—"}</td>
                <td>
                  <select className="input !py-1 !text-xs" value={u.role} onChange={(e) => setRole(u.id, e.target.value)}>
                    <option value="viewer">viewer</option>
                    <option value="trader">trader</option>
                    <option value="admin">admin</option>
                  </select>
                </td>
              </tr>
            ))}
          </Table>
        </Card>
      )}

      {tab === "plans" && (
        <Card title="الخطط والأسعار (قابلة للتعديل)">
          <Table head={["الخطة", "شهري", "سنوي", "حد الأسهم", "تداول آلي", "تحديث السعر"]}>
            {plans.map((p) => (
              <tr key={p.code}>
                <td>{p.name_ar}</td>
                <td className="tabular-nums">{fmtNum(p.price_monthly)}</td>
                <td className="tabular-nums">{fmtNum(p.price_yearly)}</td>
                <td className="tabular-nums">{p.max_symbols}</td>
                <td>{p.allows_autonomous ? <Badge tone="green">نعم</Badge> : <Badge tone="slate">لا</Badge>}</td>
                <td>
                  <input
                    className="input !w-24 !py-1 !text-xs"
                    type="text"
                    defaultValue={String(p.price_monthly)}
                    onBlur={(e) => updatePrice(p.code, Number(normalizeNumber(e.target.value)))}
                  />
                </td>
              </tr>
            ))}
          </Table>
        </Card>
      )}

      {tab === "settings" && (
        <Card title="إعدادات المنصة">
          {settings ? (
            <div className="space-y-2 text-xs text-slate-300">
              <div className="flex items-center justify-between">
                <span>مزوّد بيانات السوق</span>
                <Badge tone="amber">{settings.data_provider} (SYNTHETIC)</Badge>
              </div>
              <div className="flex items-center justify-between">
                <span>التداول الحقيقي</span>
                <Badge tone="red">مقفول — يحتاج ترخيصًا وموافقة وسيط واختبارات كاملة</Badge>
              </div>
              <p className="text-[11px] leading-5 text-slate-500">
                محاولة تفعيل التداول الحقيقي من الـAPI تُرفض بـ403 بحكم التصميم، وليست إعدادًا قابلًا للتغيير من الواجهة.
              </p>
            </div>
          ) : (
            <Empty text="—" />
          )}
        </Card>
      )}

      {tab === "strategy" && strategy && (
        <Card title={`أوزان محرك القرار${strategy.version ? ` — الإصدار ${strategy.version}` : ""}`} action={<button className="btn-primary" onClick={saveWeights}>حفظ</button>}>
          <div className="grid gap-3 md:grid-cols-3">
            {Object.entries(strategy.weights).map(([k, v]) => (
              <div key={k}>
                <label className="label">{k}</label>
                <input
                  className="input tabular-nums"
                  type="number"
                  step="1"
                  value={v}
                  onChange={(e) => setStrategy({ ...strategy, weights: { ...strategy.weights, [k]: Number(e.target.value) } })}
                />
              </div>
            ))}
            {Object.entries(strategy.thresholds).map(([k, v]) => (
              <div key={k}>
                <label className="label">حد: {k}</label>
                <input
                  className="input tabular-nums"
                  type="number"
                  step="0.5"
                  value={v}
                  onChange={(e) => setStrategy({ ...strategy, thresholds: { ...strategy.thresholds, [k]: Number(e.target.value) } })}
                />
              </div>
            ))}
          </div>
          <p className="mt-2 text-[11px] leading-5 text-slate-500">
            الأوزان تُطبَّع تلقائيًا إلى 100%. أي تغيير يُسجَّل في سجل التدقيق مع الإصدار السابق والجديد.
          </p>
        </Card>
      )}

      {tab === "audit" && (
        <Card title="سجل التدقيق (إلحاقي — للقراءة فقط)">
          <Table head={["الوقت", "الفاعل", "الإجراء", "الكيان", "المعرّف"]}>
            {audit.map((e) => (
              <tr key={e.id}>
                <td className="text-slate-400">{new Date(e.ts).toLocaleString("ar-EG")}</td>
                <td>{e.actor}</td>
                <td><Badge tone="blue">{e.action}</Badge></td>
                <td className="text-slate-400">{e.entity}</td>
                <td className="text-slate-500">{e.entity_id ?? "—"}</td>
              </tr>
            ))}
          </Table>
        </Card>
      )}
    </div>
  );
}
