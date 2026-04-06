import type { Metadata } from "next";
import "./globals.css";

import { Providers } from "@/components/providers/Providers";

export const metadata: Metadata = {
  title: "systemRAG",
  description: "Dashboard de orquestación RAG",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="es">
      <body className="min-h-screen bg-slate-950 text-slate-50">
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}

