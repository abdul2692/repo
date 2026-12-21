import { AlertCircle, ArrowRight, CheckCircle2, Circle, Loader2 } from "lucide-react";
import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { ApiError, apiFetch } from "../lib/api";
import type { RepoStatus } from "../types/api";

const DEFAULT_STEPS = [
  "Cloning repository",
  "Filtering dependencies and build files",
  "Parsing functions and classes",
  "Detecting features",
  "Generating questions and answers",
  "Validating questions",
  "Building exercises and verifying tests",
];

export function AnalyzeProgressPage() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();

  const [statusData, setStatusData] = useState<RepoStatus | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!id) return;
    let cancelled = false;
    let timer: number | undefined;

    const poll = async () => {
      try {
        const res = await apiFetch<RepoStatus>(`/repos/${id}/status`);
        if (cancelled) return;
        setStatusData(res);

        if (res.status === "ready") {
          timer = window.setTimeout(() => {
            if (!cancelled) navigate(`/repos/${id}`, { replace: true });
          }, 700);
          return;
        }
        if (res.status === "failed") {
          return;
        }
        timer = window.setTimeout(() => void poll(), 1400);
      } catch (err) {
        if (!cancelled) {
          setError(err instanceof ApiError ? err.message : "Could not check repository status.");
        }
      }
    };

    void poll();
    return () => {
      cancelled = true;
      if (timer) window.clearTimeout(timer);
    };
  }, [id, navigate]);

  const labels = statusData?.steps.length
    ? statusData.steps.map((s) => s.label)
    : DEFAULT_STEPS;

  const activeIdx = statusData
    ? statusData.status === "ready"
      ? labels.length
      : Math.max(
          0,
          labels.findIndex((label) => label.toLowerCase() === statusData.progress_step.toLowerCase()),
        )
    : 0;

  return (
    <div className="mx-auto max-w-2xl px-4 py-12 sm:px-6">
      <div className="rounded-2xl border border-slate-200 bg-white p-7 shadow-sm dark:border-slate-800 dark:bg-slate-900">
        <div className="flex items-center justify-between gap-4">
          <div>
            <p className="text-xs font-semibold uppercase tracking-wider text-brand-600 dark:text-indigo-400">
              Analysis Pipeline
            </p>
            <h1 className="mt-1 text-2xl font-bold text-slate-900 dark:text-white">
              {statusData?.status === "ready"
                ? "Repository ready!"
                : statusData?.status === "failed"
                  ? "Analysis failed"
                  : "Analyzing repository..."}
            </h1>
          </div>
          {statusData?.status !== "ready" && statusData?.status !== "failed" && !error && (
            <Loader2 className="h-6 w-6 animate-spin text-brand-600" />
          )}
        </div>

        {error && (
          <div className="mt-5 flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-700 dark:border-red-900/60 dark:bg-red-950/40 dark:text-red-300">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        {statusData?.status === "failed" && (
          <div className="mt-5 rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-700 dark:border-red-900/60 dark:bg-red-950/40 dark:text-red-300">
            <p className="font-semibold">Could not complete analysis</p>
            <p className="mt-1">{statusData.error_message || "An unexpected pipeline error occurred."}</p>
            <Link to="/dashboard" className="mt-3 inline-block font-semibold underline">
              Back to dashboard
            </Link>
          </div>
        )}

        <ul className="mt-6 space-y-3">
          {labels.map((label, idx) => {
            const done = statusData?.status === "ready" || idx < activeIdx;
            const current = statusData?.status !== "ready" && statusData?.status !== "failed" && idx === activeIdx;
            return (
              <li
                key={label}
                className={`flex items-center gap-3 rounded-xl border px-4 py-3 text-sm transition ${
                  done
                    ? "border-emerald-200 bg-emerald-50/70 text-emerald-900 dark:border-emerald-900/60 dark:bg-emerald-950/30 dark:text-emerald-200"
                    : current
                      ? "border-brand-600/40 bg-brand-50/70 font-medium text-slate-900 dark:border-indigo-700 dark:bg-brand-600/15 dark:text-white"
                      : "border-slate-200 bg-slate-50 text-slate-500 dark:border-slate-800 dark:bg-slate-950 dark:text-slate-400"
                }`}
              >
                {done ? (
                  <CheckCircle2 className="h-5 w-5 shrink-0 text-emerald-600 dark:text-emerald-400" />
                ) : current ? (
                  <Loader2 className="h-5 w-5 shrink-0 animate-spin text-brand-600 dark:text-indigo-400" />
                ) : (
                  <Circle className="h-5 w-5 shrink-0 text-slate-300 dark:text-slate-700" />
                )}
                <span>{label}</span>
              </li>
            );
          })}
        </ul>

        {statusData?.status === "ready" && (
          <div className="mt-6 flex justify-end">
            <Link
              to={`/repos/${id}`}
              className="inline-flex items-center gap-1.5 rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white transition hover:bg-brand-700"
            >
              View repository overview
              <ArrowRight className="h-4 w-4" />
            </Link>
          </div>
        )}
      </div>
    </div>
  );
}
