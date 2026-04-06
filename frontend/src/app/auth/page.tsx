import type { Metadata } from "next";
import { Suspense } from "react";

import { AuthPageClient } from "@/components/auth/AuthPageClient";

export const metadata: Metadata = {
  title: "Registro e inicio de sesión | systemRAG",
  description: "Accede con tu cuenta de Google",
};

function AuthFallback() {
  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-950 text-slate-400">Cargando…</div>
  );
}

export default function AuthPage() {
  return (
    <Suspense fallback={<AuthFallback />}>
      <AuthPageClient />
    </Suspense>
  );
}
