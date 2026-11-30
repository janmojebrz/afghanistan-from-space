import type { Metadata, Viewport } from "next";
import { Inter, Noto_Sans_Arabic } from "next/font/google";
import "./globals.css";

// Fonts are downloaded at build time and served from this site (no runtime requests to Google).
const inter = Inter({ variable: "--font-inter", subsets: ["latin", "cyrillic"], display: "swap" });
// Noto Sans Arabic covers Dari and all Pashto letters (ښ ږ ځ څ ټ ډ ړ ګ ڼ ۍ ې).
const notoArabic = Noto_Sans_Arabic({ variable: "--font-noto-arabic", subsets: ["arabic"], weight: ["400", "500", "700"], display: "swap" });

export const metadata: Metadata = {
  title: "Afghanistan from Space",
  description: "Night-time lights from NASA satellites as a measure of change in Afghanistan since 2021, by province, with every number linked to its source.",
};

export const viewport: Viewport = { themeColor: "#0b1220", width: "device-width", initialScale: 1 };

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en" data-theme="dark" className={`${inter.variable} ${notoArabic.variable} h-full antialiased`}>
      <body className="min-h-full">{children}</body>
    </html>
  );
}
