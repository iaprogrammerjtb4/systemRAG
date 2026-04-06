const path = require("path");
const fs = require("fs");

/**
 * Next.js solo carga .env desde /frontend por defecto.
 * Este monorepo suele tener credenciales en la raíz (../.env); las fusionamos en process.env
 * antes de que arranque Next (misma máquina que usa el backend).
 */
function mergeEnvFile(filePath, { override } = { override: false }) {
  if (!fs.existsSync(filePath)) return;
  const text = fs.readFileSync(filePath, "utf8");
  for (let line of text.split(/\r?\n/)) {
    line = line.trim();
    if (!line || line.startsWith("#")) continue;
    const eq = line.indexOf("=");
    if (eq <= 0) continue;
    const key = line.slice(0, eq).trim();
    let val = line.slice(eq + 1).trim();
    if (
      (val.startsWith('"') && val.endsWith('"')) ||
      (val.startsWith("'") && val.endsWith("'"))
    ) {
      val = val.slice(1, -1);
    }
    if (!key) continue;
    if (override || process.env[key] === undefined) {
      process.env[key] = val;
    }
  }
}

const frontendRoot = __dirname;
const repoRoot = path.join(frontendRoot, "..");
mergeEnvFile(path.join(repoRoot, ".env"), { override: false });
mergeEnvFile(path.join(repoRoot, ".env.local"), { override: true });
mergeEnvFile(path.join(frontendRoot, ".env.local"), { override: true });

/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
};

module.exports = nextConfig;
