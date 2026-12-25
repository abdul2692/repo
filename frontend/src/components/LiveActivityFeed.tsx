import { createRealtimeClient, type SealedLiveQuery } from "@neon/realtime/client";
import { RealtimeProvider, useLiveQuery } from "@neon/realtime-react";
import { Activity, Radio } from "lucide-react";
import { useCallback, useEffect, useMemo, useState } from "react";

export interface LiveActivityRow {
  id: string;
  title: string;
  source: string;
  created_at: Date | string;
}

const REALTIME_URL = import.meta.env.VITE_NEON_REALTIME_URL as string | undefined;

interface LiveActivityListProps {
  sealedQuery: SealedLiveQuery<LiveActivityRow>;
  refreshQuery: () => Promise<SealedLiveQuery<LiveActivityRow>>;
}

function LiveActivityList({ sealedQuery, refreshQuery }: LiveActivityListProps) {
  const { data, status, error } = useLiveQuery(sealedQuery, { refreshQuery });

  if (status === "error") {
    return (
      <p className="text-xs text-rose-600 dark:text-rose-400">
        Live updates stopped: {error?.message ?? "connection error"}
      </p>
    );
  }

  if (data === undefined) {
    return <p className="text-xs text-slate-500">Connecting to live feed...</p>;
  }

  return (
    <div className="space-y-2">
      <div className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-emerald-600 dark:text-emerald-400">
        <Radio className="h-3.5 w-3.5" />
        <span>{status === "live" ? "Live" : status}</span>
      </div>
      {data.length === 0 ? (
        <p className="text-xs text-slate-500">No activity rows yet.</p>
      ) : (
        <ul className="space-y-1.5">
          {data.map((row) => (
            <li
              key={row.id}
              className="flex items-center justify-between gap-2 rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs dark:border-slate-800 dark:bg-slate-950"
            >
              <span className="truncate font-medium text-slate-800 dark:text-slate-200">{row.title}</span>
              <span className="shrink-0 font-mono text-[10px] text-slate-500">{row.source}</span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

/**
 * Drop-in Neon Realtime component using @neon/realtime/client and @neon/realtime-react.
 * Fetches short-lived sealed queries from your trusted server endpoint (never ships secrets to browser).
 */
export function LiveActivityFeed({ sealEndpoint = "/api/realtime/activity" }: { sealEndpoint?: string }) {
  const [sealedQuery, setSealedQuery] = useState<SealedLiveQuery<LiveActivityRow> | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);

  const client = useMemo(() => {
    if (!REALTIME_URL) return null;
    return createRealtimeClient({ url: REALTIME_URL });
  }, []);

  const fetchSealed = useCallback(async (): Promise<SealedLiveQuery<LiveActivityRow>> => {
    const res = await fetch(sealEndpoint, { method: "POST" });
    if (!res.ok) {
      throw new Error(`Could not seal live query (${res.status})`);
    }
    return (await res.json()) as SealedLiveQuery<LiveActivityRow>;
  }, [sealEndpoint]);

  useEffect(() => {
    if (!client) return;
    let active = true;
    fetchSealed()
      .then((q) => {
        if (active) setSealedQuery(q);
      })
      .catch((err) => {
        if (active) setLoadError(err instanceof Error ? err.message : "Could not load sealed query.");
      });
    return () => {
      active = false;
      client.close();
    };
  }, [client, fetchSealed]);

  if (!REALTIME_URL || !client) {
    return (
      <div className="rounded-xl border border-dashed border-slate-300 bg-white p-4 text-xs text-slate-500 dark:border-slate-800 dark:bg-slate-900">
        Set <code className="font-mono">VITE_NEON_REALTIME_URL</code> and expose <code className="font-mono">{sealEndpoint}</code> on your server to enable live browser updates.
      </div>
    );
  }

  return (
    <RealtimeProvider client={client}>
      <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm dark:border-slate-800 dark:bg-slate-900">
        <div className="mb-3 flex items-center gap-2 text-sm font-bold text-slate-900 dark:text-white">
          <Activity className="h-4 w-4 text-brand-600" />
          <span>Live Activity (Neon Realtime)</span>
        </div>
        {loadError ? (
          <p className="text-xs text-rose-600 dark:text-rose-400">{loadError}</p>
        ) : !sealedQuery ? (
          <p className="text-xs text-slate-500">Sealing live query...</p>
        ) : (
          <LiveActivityList sealedQuery={sealedQuery} refreshQuery={fetchSealed} />
        )}
      </div>
    </RealtimeProvider>
  );
}
