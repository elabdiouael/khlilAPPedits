import type { Metadata, Viewport } from "next";
import { Alexandria } from "next/font/google";
import { LangProvider } from "../lib/i18n";
import "./globals.css";

const alexandria = Alexandria({ subsets: ["arabic", "latin"], display: "swap" });

export const metadata: Metadata = {
  title: "صورك بالمقاس المطلوب · Tus fotos a la medida",
  description: "اضبط صورك على المقاس والحجم المطلوبين داخل متصفحك. Ajusta tus fotos a la medida y el peso exactos, en tu navegador.",
};

export const viewport: Viewport = { themeColor: "#0c4a3b" };

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ar" dir="rtl" className={alexandria.className} suppressHydrationWarning>
      <body>
        <LangProvider>{children}</LangProvider>
      </body>
    </html>
  );
}
