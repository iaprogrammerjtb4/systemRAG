import { NextResponse } from "next/server";

import { googleAuthEnvStatus } from "@/lib/auth";

/** Indica si el servidor puede iniciar OAuth con Google (sin filtrar secretos). */
export function GET() {
  return NextResponse.json(googleAuthEnvStatus());
}
