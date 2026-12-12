import type { Metadata } from "next";
import "./globals.css";
import BrandFooter from "@/components/BrandFooter";
import ArabicDigits from "@/components/ArabicDigits";

export const metadata: Metadata = {
  title: "AI Trading Intelligence",
  description: "منصة تحليل وإدارة التداول في السوق السعودي — نسخة محاكاة",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ar" dir="rtl" className="dark">
      <body>
        {children}
        <ArabicDigits />
        <BrandFooter />
      </body>
    </html>
  );
}
