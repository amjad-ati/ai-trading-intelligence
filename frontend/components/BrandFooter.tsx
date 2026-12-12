"use client";

export default function BrandFooter() {
  return (
    <footer className="mt-8 border-t border-slate-800/60 px-4 py-5 text-center text-xs text-slate-500">
      <div className="flex flex-wrap items-center justify-center gap-2">
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img src="/brand/thurya-mark-official.svg" alt="شعار ثريا الصحراء" style={{ height: 20, width: 20 }} />
        <span>طُوّرت بواسطة شركة ثريا الصحراء للذكاء الاصطناعي</span>
      </div>
    </footer>
  );
}
