"use client";

import { useSession } from "next-auth/react";
import { useEffect, useState } from "react";

/**
 * Tras el primer OAuth de un usuario de Google, `session.isNewUser` es true: mostramos bienvenida una sola vez por navegador.
 */
export function SessionWelcomeBanner() {
  const { data: session, status } = useSession();
  const [visible, setVisible] = useState(false);

  useEffect(() => {
    if (status !== "authenticated" || !session?.user?.id) return;
    if (!session.isNewUser) return;
    const key = `systemrag_welcome_${session.user.id}`;
    if (typeof window === "undefined") return;
    if (sessionStorage.getItem(key)) return;
    sessionStorage.setItem(key, "1");
    setVisible(true);
    const t = window.setTimeout(() => setVisible(false), 8000);
    return () => window.clearTimeout(t);
  }, [status, session?.user?.id, session?.isNewUser]);

  if (!visible) return null;

  return (
    <div className="border-b border-emerald-900/50 bg-emerald-950/50 px-4 py-2 text-center text-sm text-emerald-100">
      Cuenta nueva: sesión creada. Bienvenido a systemRAG.
    </div>
  );
}
