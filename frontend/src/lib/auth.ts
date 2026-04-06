import type { NextAuthOptions } from "next-auth";
import GoogleProvider from "next-auth/providers/google";

function googleClientId(): string {
  return (
    process.env.GOOGLE_CLIENT_ID_FRONTEND?.trim() ||
    process.env.GOOGLE_CLIENT_ID?.trim() ||
    ""
  );
}

function googleClientSecret(): string {
  return (
    process.env.GOOGLE_CLIENT_SECRET_FRONTEND?.trim() ||
    process.env.GOOGLE_CLIENT_SECRET?.trim() ||
    ""
  );
}

/** Client ID de app web de Google (evita aceptar placeholders tipo `your_google_client_id`). */
const GOOGLE_WEB_CLIENT_ID_RE =
  /^[0-9]+-[a-zA-Z0-9_-]+\.apps\.googleusercontent\.com$/;

export function isGoogleWebClientIdFormat(id: string): boolean {
  return GOOGLE_WEB_CLIENT_ID_RE.test(id.trim());
}

/**
 * Sesión de usuario (login con Google) vía NextAuth.
 * Independiente del OAuth del backend para Drive (:8000/auth/google).
 *
 * Variables (raíz del repo .env o frontend/.env.local):
 *   GOOGLE_CLIENT_ID_FRONTEND + GOOGLE_CLIENT_SECRET_FRONTEND
 *   o GOOGLE_CLIENT_ID + GOOGLE_CLIENT_SECRET (mismas que el backend)
 *
 * Redirect en Google Cloud:
 *   {NEXTAUTH_URL}/api/auth/callback/google
 */
function computeGoogleOAuthReady(): boolean {
  const id = googleClientId();
  return Boolean(id && googleClientSecret() && isGoogleWebClientIdFormat(id));
}

const googleConfigured = computeGoogleOAuthReady();

/** Estado de env para la página /auth y diagnósticos (sin exponer secretos). */
export function googleAuthEnvStatus() {
  const id = googleClientId();
  const secret = googleClientSecret();
  return {
    hasNextAuthSecret: Boolean(process.env.NEXTAUTH_SECRET?.trim()),
    configured: Boolean(id && secret),
    clientIdFormatOk: isGoogleWebClientIdFormat(id),
    oauthReady: computeGoogleOAuthReady(),
  };
}

/**
 * IDs de Google (`providerAccountId`) que ya han iniciado sesión al menos una vez en este proceso Node.
 * - Si NO está en el set → primera vez en esta app → tratamos como registro (`isNewUser: true`) y abrimos sesión JWT.
 * - Si ya está → login recurrente (`isNewUser: false`), misma sesión JWT al completar OAuth.
 * En producción con varias réplicas, sustituir por Redis/DB.
 */
const knownGoogleAccountIds = new Set<string>();

export const authOptions: NextAuthOptions = {
  providers: googleConfigured
    ? [
        GoogleProvider({
          clientId: googleClientId(),
          clientSecret: googleClientSecret(),
          authorization: {
            params: {
              prompt: "consent",
              access_type: "offline",
              response_type: "code",
            },
          },
        }),
      ]
    : [],
  session: {
    strategy: "jwt",
    maxAge: 30 * 24 * 60 * 60,
  },
  pages: {
    signIn: "/auth",
  },
  callbacks: {
    async signIn() {
      // Siempre permitimos el flujo OAuth; la “cuenta” en nuestra app es la sesión JWT.
      return true;
    },
    async jwt({ token, account }) {
      // Momento en que Google devuelve tokens (cada login/registro exitoso por OAuth).
      if (account?.provider === "google" && account.providerAccountId) {
        const googleUserId = account.providerAccountId;
        const alreadyKnown = knownGoogleAccountIds.has(googleUserId);
        // Solo se escribe en este callback (con `account`). Puede quedar true en el JWT hasta el próximo OAuth;
        // la UI de bienvenida debe usar sessionStorage u otra señal de “ya mostrado”.
        token.isNewUser = !alreadyKnown;
        knownGoogleAccountIds.add(googleUserId);
      }

      if (account?.access_token) {
        token.accessToken = account.access_token;
      }
      if (account?.refresh_token) {
        token.refreshToken = account.refresh_token;
      }
      return token;
    },
    async session({ session, token }) {
      if (session.user) {
        session.user.id = token.sub ?? undefined;
      }
      session.accessToken = token.accessToken as string | undefined;
      session.isNewUser = token.isNewUser === true;
      return session;
    },
  },
  secret: process.env.NEXTAUTH_SECRET,
  debug: process.env.NODE_ENV === "development",
};

/** Hay ID y secreto no vacíos (pueden ser placeholders del .env.example). */
export function isGoogleAuthConfigured(): boolean {
  return Boolean(googleClientId() && googleClientSecret());
}

/** Listo para OAuth real: credenciales presentes y Client ID con forma válida de Google. */
export function isGoogleOAuthReady(): boolean {
  return computeGoogleOAuthReady();
}
