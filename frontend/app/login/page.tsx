"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

import { ApiError, post, setSession, type User } from "@/lib/api";
import BrandHero from "@/components/BrandHero";
import { ErrorBox } from "@/components/ui";

type LoginResponse = { access_token: string; refresh_token: string; user: User };

export default function LoginPage() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      const data = await post<LoginResponse>("/api/auth/login", { email, password });
      setSession(data.access_token, data.refresh_token, data.user);
      router.replace("/dashboard");
    } catch (err) {
      const msg = err instanceof ApiError ? String(err.detail) : "تعذّر تسجيل الدخول";
      setError(msg);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="flex min-h-screen items-center justify-center p-6">
      <div className="w-full max-w-md">
        <BrandHero />
        <div className="card">
          <div className="mb-1 text-xl font-semibold text-emerald-400">AI Trading Intelligence</div>
          <p className="mb-4 text-xs leading-6 text-slate-400">
            منصة تحليل وإدارة التداول في السوق السعودي. النسخة الحالية تعمل على بيانات موسومة وتداول ورقي فقط.
          </p>
          <form onSubmit={submit} className="space-y-3">
            <div>
              <label className="label" htmlFor="email">
                البريد الإلكتروني
              </label>
              <input id="email" className="input" type="email" value={email} onChange={(e) => setEmail(e.target.value)} required />
            </div>
            <div>
              <label className="label" htmlFor="password">
                كلمة المرور
              </label>
              <input
                id="password"
                className="input"
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
              />
            </div>
            {error && <ErrorBox message={error} />}
            <button className="btn-primary w-full" disabled={busy} type="submit">
              {busy ? "جارٍ الدخول…" : "تسجيل الدخول"}
            </button>
          </form>
          <div className="mt-4 rounded-lg border border-white/10 bg-white/5 p-3 text-[11px] leading-6 text-slate-400">
            حسابات التهيئة التجريبية (تُغيَّر من متغيرات البيئة):
            <br />
            مدير: admin@ati.local / Admin#2026
            <br />
            عميل تجريبي: demo@ati.local / Demo#2026
          </div>
        </div>
      </div>
    </div>
  );
}
