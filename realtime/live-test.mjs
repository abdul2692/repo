import crypto from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import pg from "pg";
import { createRealtimeClient } from "@neon/realtime/client";
import { loadLocalEnv, sealLiveActivityQuery } from "./server.mjs";

const { Pool } = pg;

async function main() {
  loadLocalEnv();

  const databaseUrl = process.env.DATABASE_URL;
  const realtimeUrl = process.env.NEON_REALTIME_URL;
  if (!databaseUrl || !realtimeUrl || !process.env.NEON_REALTIME_SECRET) {
    throw new Error("Missing DATABASE_URL, NEON_REALTIME_URL, or NEON_REALTIME_SECRET in .env.local");
  }

  // Ensure the Neon Postgres URL uses verify-full cleanly without printing it.
  const connString = databaseUrl.includes("sslmode=require")
    ? databaseUrl.replace("sslmode=require", "sslmode=verify-full")
    : databaseUrl;

  const pool = new Pool({ connectionString: connString });
  const schemaSql = fs.readFileSync(path.resolve(process.cwd(), "realtime/schema.sql"), "utf8");
  await pool.query(schemaSql);
  console.log("1. Table `live_activity` ensured (UUID PRIMARY KEY, RLS disabled).");

  // Seal the live query strictly on the server side (local Web Crypto).
  const sealedQuery = await sealLiveActivityQuery(20);
  console.log(
    "2. Query sealed on server:",
    JSON.stringify({
      queryFingerprint: sealedQuery.queryFingerprint.slice(0, 16) + "...",
      expiresInSec: Math.round((sealedQuery.expiresAt - Date.now()) / 1000),
    }),
  );

  // Subscribe with Neon's Realtime client SDK.
  const client = createRealtimeClient({ url: realtimeUrl });
  const subscription = client.subscribe(sealedQuery);

  const insertedId = crypto.randomUUID();
  const insertedTitle = `Neon Realtime live check (${new Date().toISOString()})`;
  let didInsert = false;
  let txidFromWrite = null;

  await new Promise((resolve, reject) => {
    const timer = setTimeout(() => {
      reject(new Error("Timed out waiting for live query update from Neon Realtime."));
    }, 30_000);

    const stopChange = subscription.onChange(async (snapshot) => {
      if (snapshot.status === "error") {
        clearTimeout(timer);
        stopChange();
        reject(new Error(`Subscription error: ${snapshot.error?.code ?? "unknown"} - ${snapshot.error?.message ?? ""}`));
        return;
      }

      if (snapshot.status === "live" && !didInsert) {
        didInsert = true;
        console.log(`3. Subscriber reached status=live (initial rows: ${snapshot.data?.length ?? 0}).`);
        try {
          const res = await pool.query(
            `INSERT INTO live_activity (id, title, source)
             VALUES ($1::uuid, $2, $3)
             RETURNING id, title, source, created_at, pg_current_xact_id()::text AS txid`,
            [insertedId, insertedTitle, "realtime-smoke-test"],
          );
          txidFromWrite = res.rows[0].txid;
          console.log(`4. Inserted row id=${insertedId} (txid=${txidFromWrite}). Waiting for live push...`);
        } catch (err) {
          clearTimeout(timer);
          stopChange();
          reject(err);
        }
        return;
      }

      if (didInsert && snapshot.data) {
        const match = snapshot.data.find((row) => row.id === insertedId);
        if (match) {
          clearTimeout(timer);
          stopChange();
          console.log("5. Subscriber RECEIVED inserted row live!");
          console.log(
            JSON.stringify(
              {
                id: match.id,
                title: match.title,
                source: match.source,
                created_at: match.created_at instanceof Date ? match.created_at.toISOString() : match.created_at,
                totalRowsInSnapshot: snapshot.data.length,
                writeTxid: txidFromWrite,
              },
              null,
              2,
            ),
          );
          resolve();
        }
      }
    });
  });

  subscription.unsubscribe();
  client.close();
  await pool.end();
  console.log("6. Cleanly unsubscribed and closed connections.");
}

main().catch((err) => {
  console.error("LIVE QUERY TEST FAILED:", err instanceof Error ? err.message : err);
  process.exit(1);
});
