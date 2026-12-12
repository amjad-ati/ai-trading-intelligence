"use client";

import { useState } from "react";

export default function BrandHero({ compact = false }: { compact?: boolean }) {
  const [logoOk, setLogoOk] = useState(false); // يُفعَّل عند إضافة ملف الشعار
  return (
    <div className={`brand-hero ${compact ? "brand-hero-compact" : ""}`}>
      {logoOk && (
        // eslint-disable-next-line @next/next/no-img-element
        <img
          src="/brand/thurya-logo.png"
          alt="شعار شركة ثريا الصحراء للذكاء الاصطناعي"
          style={{ height: compact ? 48 : 72, width: "auto" }}
          onError={() => setLogoOk(false)}
        />
      )}
      <div className="brand-name shimmer">ثريا الصحراء</div>
      <div className="brand-sub">شركة ثريا الصحراء للذكاء الاصطناعي</div>
    </div>
  );
}
