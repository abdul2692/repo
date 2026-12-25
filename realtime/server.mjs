import fs from "node:fs";
import path from "node:path";
import { createRealtime, rawSql } from "@neon/realtime/server";

/**
 * Load key=value entries from .env.local into process.env without logging values.
 */
export function loadLocalEnv(envPath = path.resolve(process.cwd(), ".env.local")) {
  if (!fs.existsSync(envPath)) return;
  const content = fs.readFileSync(envPath, "utf8");
  for (const rawLine of content.split(/\r?\n/)) {
    const line = rawLine.trim();
    if (!line || line.startsWith("#")) continue;
    const eqIdx = line.indexOf("=");
    if (eqIdx === -1) continue;
    const key = line.slice(0, eqIdx).trim();
    const value = line.slice(eqIdx + 1).trim().replace(/^["']|["']$/g, "");
    if (key && !(key in process.env)) {
      process.env[key] = value;
    }
  }
}

export function getDatabaseNameFromUrl(databaseUrl) {
  const parsed = new URL(databaseUrl);
  return parsed.pathname.replace(/^\//, "") || "neondb";
}

export function createRealtimeSealer() {
  loadLocalEnv();
  const secret = process.env.NEON_REALTIME_SECRET;
  const databaseUrl = process.env.DATABASE_URL;
  if (!secret || !databaseUrl) {
    throw new Error("Missing NEON_REALTIME_SECRET or DATABASE_URL in environment/.env.local");
  }
  const db = getDatabaseNameFromUrl(databaseUrl);
  return createRealtime({
    secret,
    db,
    debugMode: process.env.NODE_ENV !== "production",
  });
}

/**
 * Read-only, deterministic live query on live_activity (single SELECT, no semicolon).
 */
export function liveActivityQuery(limit = 25) {
  const safeLimit = Math.max(1, Math.min(100, Number.isInteger(limit) ? limit : 25));
  return rawSql(
    "SELECT id, title, source, created_at FROM live_activity ORDER BY created_at DESC LIMIT $1",
    [safeLimit],
  );
}

/**
 * Seal the live_activity query on the trusted server so clients cannot inspect or alter SQL/params.
 */
export async function sealLiveActivityQuery(limit = 25) {
  const realtime = createRealtimeSealer();
  return realtime.seal({ query: liveActivityQuery(limit) });
}
