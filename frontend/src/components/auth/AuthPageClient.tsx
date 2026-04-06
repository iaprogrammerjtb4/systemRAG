"use client";

import { motion } from "framer-motion";
import Link from "next/link";
import { signIn, useSession } from "next-auth/react";
import { useEffect, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";

type AuthReady = {
  configured: boolean;
  hasNextAuthSecret: boolean;
  clientIdFormatOk: boolean;
  oauthReady: boolean;
};

/**
 * Un solo flujo con Google:
 * - Usuario ya conocido por la app → inicio de sesión (JWT renovado).
 * - Usuario nuevo → misma pantalla; al volver de Google se crea la sesión (registro implícito).
 */
export function AuthPageClient() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const { data: session, status } = useSession();
  const [authReady, setAuthReady] = useState<AuthReady | null>(null);
  const error = searchParams.get("error");

  useEffect(() => {
    void fetch("/api/auth/google-ready")
      .then((r) => r.json() as Promise<AuthReady>)
      .then(setAuthReady)
      .catch(() =>
        setAuthReady({
          configured: false,
          hasNextAuthSecret: false,
          clientIdFormatOk: false,
          oauthReady: false,
        }),
      );
  }, []);

  useEffect(() => {
    if (status === "authenticated") {
      router.replace("/");
    }
  }, [status, router]);

  const missingEnv = authReady && (!authReady.configured || !authReady.hasNextAuthSecret);
  const badClientId =
    authReady &&
    authReady.configured &&
    authReady.hasNextAuthSecret &&
    !authReady.clientIdFormatOk;
  const canSignIn = authReady && authReady.oauthReady && authReady.hasNextAuthSecret;

  if (status === "loading" || status === "authenticated") {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-950 text-slate-400">
        {status === "authenticated" ? "Redirigiendo…" : "Cargando…"}
      </div>
    );
  }

  const googleButtonClass =
    "flex w-full items-center justify-center gap-2 rounded-lg border border-slate-600 bg-slate-900 px-4 py-3 text-sm font-medium text-slate-100 transition hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-50";

  return (
    <div className="min-h-screen bg-slate-950 px-4 py-12 text-slate-50">
      <div className="mx-auto max-w-md">
        <div className="mb-8 text-center">
          <Link href="/" className="text-sm text-sky-400 hover:underline">
            ← Volver al dashboard
          </Link>
          <h1 className="mt-6 text-2xl font-semibold tracking-tight">Acceso a systemRAG</h1>
          <p className="mt-3 text-sm leading-relaxed text-slate-400">
            Si <strong className="text-slate-300">ya tienes cuenta</strong> (has entrado antes con Google), se iniciará tu sesión.
            Si <strong className="text-slate-300">es tu primera vez</strong>, se <strong className="text-slate-300">creará la sesión</strong>{" "}
            automáticamente al autorizar con Google. Un solo botón para ambos casos.
          </p>
        </div>

        {error ? (
          <div className="mb-6 rounded-lg border border-red-900/50 bg-red-950/40 px-4 py-3 text-sm text-red-200">
            No se pudo completar el acceso ({error}). Revisa la configuración OAuth y la URI de redirección en Google Cloud,
            luego reinicia el servidor de desarrollo.
          </div>
        ) : null}

        {missingEnv ? (
          <div className="mb-6 rounded-lg border border-amber-900/50 bg-amber-950/30 px-4 py-3 text-sm text-amber-100">
            <p className="font-medium">Configuración incompleta</p>
            <ul className="mt-2 list-inside list-disc text-amber-200/90">
              {!authReady?.hasNextAuthSecret ? <li>Añade <code className="rounded bg-slate-900 px-1">NEXTAUTH_SECRET</code> al .env</li> : null}
              {!authReady?.configured ? (
                <li>
                  Añade <code className="rounded bg-slate-900 px-1">GOOGLE_CLIENT_ID</code> y{" "}
                  <code className="rounded bg-slate-900 px-1">GOOGLE_CLIENT_SECRET</code>
                </li>
              ) : null}
              <li className="mt-1">
                Redirect URI:{" "}
                <code className="break-all text-amber-50">http://localhost:3000/api/auth/callback/google</code>
              </li>
            </ul>
          </div>
        ) : null}

        {badClientId ? (
          <div className="mb-6 rounded-lg border border-red-900/50 bg-red-950/35 px-4 py-3 text-sm text-red-100">
            <p className="font-medium">Client ID de Google no válido (error 401: invalid_client)</p>
            <p className="mt-2 text-red-200/90">
              Sustituye los valores de ejemplo del <code className="rounded bg-slate-900 px-1">.env</code> por el{" "}
              <strong>ID de cliente</strong> real de tipo aplicación web en Google Cloud (termina en{" "}
              <code className="rounded bg-slate-900 px-1">.apps.googleusercontent.com</code>). Reinicia el servidor
              de desarrollo después de guardar.
            </p>
          </div>
        ) : null}

        <motion.div
          initial={{ opacity: 0, y: 8 }}
          animate={{ opacity: 1, y: 0 }}
          className="rounded-xl border border-slate-800 bg-slate-900/40 p-6"
        >
          <h2 className="text-center text-lg font-semibold text-white">Continuar con Google</h2>
          <button
            type="button"
            disabled={!canSignIn}
            className={`${googleButtonClass} mt-5`}
            onClick={() => signIn("google", { callbackUrl: "/" })}
          >
            <GoogleGlyph />
            Entrar o registrarse
          </button>
        </motion.div>
      </div>
    </div>
  );
}

function GoogleGlyph() {
  return (
    <svg className="h-5 w-5" viewBox="0 0 24 24" aria-hidden="true">
      <path
        fill="currentColor"
        d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z"
      />
      <path
        fill="currentColor"
        d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z"
      />
      <path
        fill="currentColor"
        d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.07H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.93l2.85-2.22.81-.62z"
      />
      <path
        fill="currentColor"
        d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.07l3.66 2.84c.87-2.6 3.3-4.53 6.16-4.53z"
      />
    </svg>
  );
}
