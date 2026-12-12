"use client";

import { useState } from "react";

export default function BrandFooter() {
  const [logoOk, setLogoOk] = useState(false); // يُفعَّل عند إضافة ملف الشعار
  return (
    <footer className="mt-8 border-t border-slate-800/60 px-4 py-5 text-center text-xs text-slate-500">
      <div className="flex flex-wrap items-center justify-center gap-2">
        {logoOk && (
          // eslint-disable-next-line @next/next/no-img-element
          <img
            src="/brand/thurya-logo.png"
            alt="شعار شركة ثريا الصحراء للذكاء الاصطناعي"
            height={30}
            width={30}
            style={{ height: 30, width: "auto" }}
            onError={() => setLogoOk(false)}
          />
        )}
        <span>طُوّرت بواسطة شركة ثريا الصحراء للذكاء الاصطناعي</span>
      </div>
    </footer>
  );
}
