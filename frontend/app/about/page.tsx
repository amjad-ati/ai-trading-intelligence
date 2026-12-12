import Link from "next/link";

export default function AboutPage() {
  return (
    <main className="mx-auto max-w-2xl p-6">
      <h1 className="mb-4 text-xl font-semibold text-emerald-400">حول المنصة</h1>
      <p className="mb-3 text-sm leading-7 text-slate-300">
        AI Trading Intelligence — منصة لتحليل وإدارة التداول في السوق السعودي: وكلاء تحليل متخصصون،
        محرك قرار مرجّح، محرك مخاطر مستقل بصلاحية رفض، سجل تدقيق إلحاقي، ومحرك تداول ورقي.
      </p>
      <p className="mb-3 text-sm leading-7 text-slate-400">
        النسخة الحالية تعمل على بيانات سوق مولَّدة للاختبار (SYNTHETIC)، وكل الأوامر ورقيّة عبر وسيط محاكاة.
        لا تُرسَل أي أوامر حقيقية، ولا يوجد وعد بعائد أو ضمان نتائج.
      </p>
      <p className="mt-6 text-sm font-medium text-slate-200">
        طُوّرت بواسطة شركة ثريا الصحراء للذكاء الاصطناعي
      </p>
      <p className="mt-4 text-xs text-slate-500">
        <Link href="/dashboard" className="underline">لوحة التحكم</Link>
      </p>
    </main>
  );
}
