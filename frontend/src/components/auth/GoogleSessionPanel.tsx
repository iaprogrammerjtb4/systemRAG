"use client";

import Link from "next/link";
import { signOut, useSession } from "next-auth/react";

/**
 * Resumen de sesión en el sidebar. El flujo completo de registro/login está en /auth.
 */
export function GoogleSessionPanel() {
  const { data: session, status } = useSession();

  if (status === "loading") {
    return (
      <div className="rounded-md border border-slate-800 bg-slate-900/50 p-3 text-xs text-slate-400">Cargando sesión…</div>
    );
  }

  if (!session?.user) {
    return (
      <div className="rounded-md border border-slate-800 bg-slate-900/50 p-3">
        <div className="text-xs uppercase tracking-wide text-slate-400">Cuenta</div>
        <p className="mt-1 text-xs text-slate-500">Registro e inicio de sesión con Google.</p>
        <Link
          href="/auth"
          className="mt-2 flex w-full items-center justify-center rounded-md bg-white px-3 py-2 text-sm font-medium text-slate-900 hover:bg-slate-100"
        >
          Registrarse / Entrar
        </Link>
      </div>
    );
  }

  const img = session.user.image;
  const name = session.user.name ?? session.user.email ?? "Usuario";

  return (
    <div className="rounded-md border border-slate-800 bg-slate-900/50 p-3">
      <div className="text-xs uppercase tracking-wide text-slate-400">Sesión Google</div>
      <div className="mt-2 flex items-center gap-2">
        {img ? (
          // eslint-disable-next-line @next/next/no-img-element
          <img src={img} alt="" width={32} height={32} className="h-8 w-8 rounded-full object-cover" />
        ) : (
          <div className="flex h-8 w-8 items-center justify-center rounded-full bg-slate-700 text-xs text-slate-200">
            {name.slice(0, 1).toUpperCase()}
          </div>
        )}
        <div className="min-w-0 flex-1">
          <div className="truncate text-sm font-medium text-slate-100">{name}</div>
          {session.user.email ? <div className="truncate text-xs text-slate-500">{session.user.email}</div> : null}
        </div>
      </div>
      <button
        type="button"
        onClick={() => signOut({ callbackUrl: "/auth" })}
        className="mt-2 w-full rounded-md border border-slate-600 px-3 py-1.5 text-xs text-slate-200 hover:bg-slate-800"
      >
        Cerrar sesión
      </button>
    </div>
  );
}
