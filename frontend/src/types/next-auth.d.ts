import type { DefaultSession } from "next-auth";

declare module "next-auth" {
  interface Session {
    user: DefaultSession["user"] & {
      id?: string;
    };
    accessToken?: string;
    /** true solo en el primer OAuth de este usuario de Google en este servidor (ver auth.ts). */
    isNewUser?: boolean;
  }
}

declare module "next-auth/jwt" {
  interface JWT {
    accessToken?: string;
    refreshToken?: string;
    isNewUser?: boolean;
  }
}
