"use client";

export default function BrandHero({ compact = false }: { compact?: boolean }) {
  return (
    <div className={`brand-hero ${compact ? "brand-hero-compact" : ""}`}>
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img
        src="/brand/thurya-logo-vertical-reverse.png"
        alt="شعار شركة ثريا الصحراء للذكاء الاصطناعي"
        style={{ width: compact ? 200 : 240, height: "auto" }}
      />
      <div className="brand-sub shimmer">شركة ثريا الصحراء للذكاء الاصطناعي</div>
    </div>
  );
}
