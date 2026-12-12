"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState, type ReactNode } from "react";

import { clearSession, get, getToken, getUser, type User } from "@/lib/api";
import { getLang, setLang, t, type Lang } from "@/lib/i18n";
import { Badge, WarnBox } from "@/components/ui";

type RiskProfile = { trading_mode: string; kill_switch: boolean; auto_trading_enabled: boolean };

const NAV = [
  { href: "/dashboard", key: "dashboard" as const },
  { href: "/signals", key: "signals" as const },
  { href: "/portfolio", key: "portfolio" as const },
  { href: "/orders", key: "orders" as const },
  { href: "/risk", key: "risk" as const },
  { href: "/activity", key: "activity" as const },
  { href: "/plans", key: "plans" as const },
];

const MODE_TONE: Record<string, "green" | "amber" | "blue"> = { autonomous: "green", approval: "amber", analysis: "blue" };

export default function Shell({ children }: { children: ReactNode }) {
  const router = useRouter();
  const pathname = usePathname();
  const [lang, setLangState] = useState<Lang>("ar");
  const [user, setUser] = useState<User | null>(null);
  const [profile, setProfile] = useState<RiskProfile | null>(null);

  useEffect(() => {
    if (!getToken()) {
      router.replace("/login");
      return;
    }
    const l = getLang();
    setLangState(l);
    setUser(getUser());
    get<RiskProfile>("/api/risk-profile").then(setProfile).catch(() => undefined);
  }, [router]);

  const text = t(lang);

  function switchLang() {
    const next: Lang = lang === "ar" ? "en" : "ar";
    setLang(next);
    setLangState(next);
  }

  function logout() {
    clearSession();
    router.replace("/login");
  }

  return (
    <div className="min-h-screen bg-ink-900">
      <div className="mx-auto flex w-full max-w-[1400px] flex-col gap-4 overflow-x-hidden p-4 xl:flex-row">
        <aside className="w-full xl:w-60 xl:shrink-0">
          <div className="card">
            <div className="mb-2 flex items-center gap-2">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img src="/brand/thurya-mark-official.svg" alt="شعار ثريا الصحراء" style={{ height: 32, width: 32 }} />
              <span className="brand-name-sm shimmer">ثريا الصحراء</span>
            </div>
            <div className="text-sm font-semibold text-emerald-400">{text.appName}</div>
            <div className="mt-1 text-[11px] leading-5 text-slate-400">{text.tagline}</div>
            <div className="mt-3 flex flex-wrap gap-1">
              <Badge tone="amber">{text.paper}</Badge>
              {profile && <Badge tone={MODE_TONE[profile.trading_mode] ?? "slate"}>{text[profile.trading_mode as "analysis"]}</Badge>}
              {profile?.kill_switch && <Badge tone="red">{text.killSwitch}</Badge>}
            </div>
          </div>
          <nav className="mt-3 flex flex-wrap gap-1 xl:flex-col">
            {NAV.map((item) => {
              const active = pathname === item.href;
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  className={`rounded-lg px-3 py-2 text-sm ${active ? "bg-emerald-600/20 text-emerald-300" : "text-slate-300 hover:bg-white/5"}`}
                >
                  {text[item.key]}
                </Link>
              );
            })}
            {user?.role === "admin" && (
              <Link
                href="/admin"
                className={`rounded-lg px-3 py-2 text-sm ${pathname === "/admin" ? "bg-violet-600/20 text-violet-200" : "text-slate-300 hover:bg-white/5"}`}
              >
                {text.admin}
              </Link>
            )}
          </nav>
        </aside>

        <main className="min-w-0 flex-1">
          <header className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <div>
              <h1 className="text-lg font-semibold text-slate-100">{user?.full_name || text.dashboard}</h1>
              <div className="text-[11px] text-slate-500">{user?.email}</div>
            </div>
            <div className="flex items-center gap-2">
              <button className="btn-ghost" onClick={switchLang}>
                {lang === "ar" ? "English" : "العربية"}
              </button>
              <button className="btn-ghost" onClick={logout}>
                {text.logout}
              </button>
            </div>
          </header>
          <div className="mb-3">
            <WarnBox>
              {text.syntheticWarning} — {text.paper}
            </WarnBox>
          </div>
          {children}
        </main>
      </div>
    </div>
  );
}
