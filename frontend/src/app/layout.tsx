import type { Metadata } from "next";
import "./globals.css";
import { Providers } from "./providers";

export const metadata: Metadata = {
  title: "TallySync — WhatsApp to Tally",
  description: "AI-powered invoice reconciliation for Indian CAs",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <Providers>
          <div className="min-h-screen bg-slate-50">
            <nav className="bg-white border-b border-gray-200 px-6 py-3 flex items-center gap-3">
              <div className="w-7 h-7 rounded-lg bg-blue-600 flex items-center justify-center">
                <span className="text-white text-xs font-bold">T</span>
              </div>
              <span className="font-semibold text-gray-900">TallySync</span>
              <span className="text-gray-300">|</span>
              <span className="text-sm text-gray-500">WhatsApp → Tally</span>
            </nav>
            <main className="max-w-5xl mx-auto px-4 py-8">{children}</main>
          </div>
        </Providers>
      </body>
    </html>
  );
}
