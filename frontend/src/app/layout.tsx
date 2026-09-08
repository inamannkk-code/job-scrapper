import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Universal Job Scraper & Management Platform",
  description: "Deterministic ATS & Web Scraper with Automated Deduplication and Multi-Source Ingestion",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en" className="h-full" suppressHydrationWarning>
      <body className="h-full bg-slate-50 dark:bg-slate-950 font-sans" suppressHydrationWarning>
        {children}
      </body>
    </html>
  );
}
