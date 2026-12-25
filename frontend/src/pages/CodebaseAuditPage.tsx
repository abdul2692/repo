import {
  AlertCircle,
  ArrowLeft,
  Download,
  FileCode2,
  Loader2,
  RefreshCw,
  ShieldCheck,
} from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ProGateBanner } from "../components/ProGateBanner";
import { RepoSubnav } from "../components/RepoSubnav";
import { useAuth } from "../context/AuthContext";
import { ApiError, apiDownloadBlob, apiFetch } from "../lib/api";
import type { CodebaseAudit } from "../types/api";

const SEV_STYLE: Record<string, string> = {
  critical: "bg-rose-100 text-rose-800 dark:bg-rose-950/70 dark:text-rose-300",
  high: "bg-orange-100 text-orange-800 dark:bg-orange-950/70 dark:text-orange-300",
  medium: "bg-amber-100 text-amber-800 dark:bg-amber-950/70 dark:text-amber-300",
  low: "bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300",
};

function scoreColor(score: number): string {
  if (score >= 80) return "text-emerald-600 dark:text-emerald-400";
  if (score >= 60) return "text-amber-600 dark:text-amber-400";
  return "text-rose-600 dark:text-rose-400";
}

export function CodebaseAuditPage() {
  const { id } = useParams<{ id: string }>();
  const { usage } = useAuth();
  const isPro = usage?.plan === "pro";

  const [audit, setAudit] = useState<CodebaseAudit | null>(null);
  const [loading, setLoading] = useState(true);
  const [rerunning, setRerunning] = useState(false);
  const [downloading, setDownloading] = useState(false);
  const [proBlocked, setProBlocked] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [severityFilter, setSeverityFilter] = useState<string>("all");
  const [categoryFilter, setCategoryFilter] = useState<string>("all");

  const loadAudit = useCallback(async () => {
    if (!id) return;
    setLoading(true);
    setError(null);
    try {
      const res = await apiFetch<CodebaseAudit>(`/repos/${id}/audit`);
      setAudit(res);
      setProBlocked(false);
    } catch (err) {
      if (err instanceof ApiError && err.code === "PRO_REQUIRED") setProBlocked(true);
      else setError(err instanceof ApiError ? err.message : "Could not load codebase audit.");
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => {
    if (!isPro) {
      setProBlocked(true);
      setLoading(false);
      return;
    }
    void loadAudit();
  }, [isPro, loadAudit]);

  const handleRerun = async () => {
    if (!id) return;
    setRerunning(true);
    setError(null);
    try {
      const res = await apiFetch<CodebaseAudit>(`/repos/${id}/audit`, { method: "POST" });
      setAudit(res);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not re-run audit.");
    } finally {
      setRerunning(false);
    }
  };

  const handleDownloadPdf = async () => {
    if (!id || !audit) return;
    setDownloading(true);
    setError(null);
    try {
      await apiDownloadBlob(`/repos/${id}/audit/pdf`, `${audit.repo_title}_audit_report.pdf`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not download PDF report.");
    } finally {
      setDownloading(false);
    }
  };

  if (!id) return null;

  const filteredFindings = (audit?.findings ?? []).filter((f) => {
    if (severityFilter !== "all" && f.severity !== severityFilter) return false;
    if (categoryFilter !== "all" && f.category !== categoryFilter) return false;
    return true;
  });

  return (
    <div className="mx-auto max-w-6xl px-4 py-6 sm:px-6 animate-fade-in">
      <Link
        to={`/repos/${id}`}
        className="inline-flex items-center gap-1.5 text-sm font-medium text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-white"
      >
        <ArrowLeft className="h-4 w-4" />
        Back to Repository Overview
      </Link>

      <div className="mt-3 flex flex-col justify-between gap-3 sm:flex-row sm:items-end">
        <div>
          <h1 className="flex items-center gap-2 text-2xl font-bold text-slate-900 dark:text-white">
            <ShieldCheck className="h-6 w-6 text-brand-600" />
            Codebase Audit
          </h1>
          <p className="mt-1 text-sm text-slate-600 dark:text-slate-400">
            Security, code quality, performance, maintainability, and technical debt analysis with downloadable PDF reports.
          </p>
        </div>

        {!proBlocked && audit && (
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              disabled={rerunning}
              onClick={() => void handleRerun()}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200"
            >
              {rerunning ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <RefreshCw className="h-3.5 w-3.5" />}
              Re-run Audit
            </button>
            <button
              type="button"
              disabled={downloading}
              onClick={() => void handleDownloadPdf()}
              className="inline-flex items-center gap-1.5 rounded-lg bg-brand-600 px-4 py-2 text-xs font-semibold text-white shadow-sm hover:bg-brand-700 disabled:opacity-60"
            >
              {downloading ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Download className="h-3.5 w-3.5" />}
              Export PDF Report
            </button>
          </div>
        )}
      </div>

      <RepoSubnav repoId={id} />

      {loading ? (
        <div className="flex min-h-[40vh] items-center justify-center">
          <Loader2 className="h-8 w-8 animate-spin text-brand-600" />
        </div>
      ) : proBlocked ? (
        <div className="mt-8">
          <ProGateBanner
            title="Unlock Full Codebase Audit & PDF Exports"
            description="Scan your codebase for security vulnerabilities, performance bottlenecks, maintainability risks, and technical debt — and export executive-ready PDF reports."
          />
        </div>
      ) : error || !audit ? (
        <div className="mt-6 flex items-center gap-2 rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700 dark:border-red-900/60 dark:bg-red-950/40 dark:text-red-300">
          <AlertCircle className="h-4 w-4 shrink-0" />
          <span>{error || "Audit not available."}</span>
        </div>
      ) : (
        <div className="mt-6 space-y-6">
          {/* Scores */}
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
            {[
              { label: "Overall", val: audit.overall_score },
              { label: "Security", val: audit.security_score },
              { label: "Quality", val: audit.quality_score },
              { label: "Performance", val: audit.performance_score },
              { label: "Maintainability", val: audit.maintainability_score },
              { label: "Tech Debt", val: audit.tech_debt_score },
            ].map((item) => (
              <div key={item.label} className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm dark:border-slate-800 dark:bg-slate-900">
                <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">{item.label}</p>
                <p className={`mt-1 text-2xl font-extrabold ${scoreColor(item.val)}`}>
                  {item.val}<span className="text-xs font-normal text-slate-400">/100</span>
                </p>
              </div>
            ))}
          </div>

          <div className="rounded-2xl border border-slate-200 bg-white p-5 text-sm text-slate-700 shadow-sm dark:border-slate-800 dark:bg-slate-900 dark:text-slate-300">
            {audit.summary}
          </div>

          {/* Filters */}
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex flex-wrap gap-1.5">
              {["all", "critical", "high", "medium", "low"].map((sev) => (
                <button
                  key={sev}
                  type="button"
                  onClick={() => setSeverityFilter(sev)}
                  className={`rounded-full px-3 py-1 text-xs font-semibold capitalize transition ${
                    severityFilter === sev
                      ? "bg-brand-600 text-white"
                      : "bg-slate-100 text-slate-700 hover:bg-slate-200 dark:bg-slate-800 dark:text-slate-300"
                  }`}
                >
                  {sev}
                </button>
              ))}
            </div>
            <div className="flex flex-wrap gap-1.5">
              {["all", "security", "quality", "performance", "maintainability", "tech_debt"].map((cat) => (
                <button
                  key={cat}
                  type="button"
                  onClick={() => setCategoryFilter(cat)}
                  className={`rounded-full px-3 py-1 text-xs font-semibold capitalize transition ${
                    categoryFilter === cat
                      ? "bg-slate-900 text-white dark:bg-white dark:text-slate-900"
                      : "bg-slate-100 text-slate-700 hover:bg-slate-200 dark:bg-slate-800 dark:text-slate-300"
                  }`}
                >
                  {cat.replace("_", " ")}
                </button>
              ))}
            </div>
          </div>

          {/* Findings */}
          <div className="space-y-3">
            {filteredFindings.length === 0 ? (
              <div className="rounded-xl border border-dashed border-slate-300 bg-white p-10 text-center text-sm text-slate-500 dark:border-slate-800 dark:bg-slate-900">
                No audit findings match the selected filters.
              </div>
            ) : (
              filteredFindings.map((f) => (
                <div key={f.id} className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className={`rounded-full px-2.5 py-0.5 text-[11px] font-bold uppercase ${SEV_STYLE[f.severity] ?? SEV_STYLE.low}`}>
                        {f.severity}
                      </span>
                      <span className="rounded-md bg-slate-100 px-2 py-0.5 text-xs font-medium capitalize text-slate-600 dark:bg-slate-800 dark:text-slate-300">
                        {f.category.replace("_", " ")}
                      </span>
                    </div>
                    {f.file && (
                      <span className="inline-flex items-center gap-1 rounded bg-slate-100 px-2 py-0.5 font-mono text-xs text-slate-600 dark:bg-slate-800 dark:text-slate-300">
                        <FileCode2 className="h-3.5 w-3.5" />
                        {f.file}{f.line ? `:${f.line}` : ""}
                      </span>
                    )}
                  </div>
                  <h3 className="mt-2.5 text-base font-bold text-slate-900 dark:text-white">{f.title}</h3>
                  <p className="mt-1 text-sm text-slate-600 dark:text-slate-300">{f.description}</p>
                  {f.snippet && (
                    <pre className="mt-3 overflow-x-auto rounded-lg bg-slate-950 p-3 font-mono text-xs text-slate-200">
                      {f.snippet}
                    </pre>
                  )}
                  <div className="mt-3 rounded-lg border border-emerald-200 bg-emerald-50/70 px-3.5 py-2 text-xs text-emerald-900 dark:border-emerald-900/60 dark:bg-emerald-950/30 dark:text-emerald-200">
                    <span className="font-bold">Recommendation: </span>
                    {f.recommendation}
                  </div>
                </div>
              ))
            )}
          </div>
        </div>
      )}
    </div>
  );
}
