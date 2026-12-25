import {
  AlertCircle,
  Bug,
  Check,
  ClipboardCopy,
  Clock,
  Loader2,
  ShieldAlert,
  Sparkles,
} from "lucide-react";
import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { ApiError, apiFetch } from "../lib/api";
import type { DebugSession, Repo } from "../types/api";

const SEV_COLOR: Record<string, string> = {
  critical: "bg-rose-100 text-rose-800 dark:bg-rose-950/70 dark:text-rose-300",
  high: "bg-orange-100 text-orange-800 dark:bg-orange-950/70 dark:text-orange-300",
  medium: "bg-amber-100 text-amber-800 dark:bg-amber-950/70 dark:text-amber-300",
  low: "bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300",
};

export function DebugMentorPage() {
  const { usage, refreshMe } = useAuth();
  const [repos, setRepos] = useState<Repo[]>([]);
  const [history, setHistory] = useState<DebugSession[]>([]);
  const [active, setActive] = useState<DebugSession | null>(null);

  const [errorMessage, setErrorMessage] = useState("");
  const [codeSnippet, setCodeSnippet] = useState("");
  const [language, setLanguage] = useState("javascript");
  const [repoId, setRepoId] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);

  const loadData = useCallback(async () => {
    try {
      const [repoList, debugHist] = await Promise.all([
        apiFetch<Repo[]>("/repos"),
        apiFetch<DebugSession[]>("/debug/history"),
      ]);
      setRepos(repoList.filter((r) => r.status === "ready"));
      setHistory(debugHist);
      if (debugHist.length > 0 && !active) {
        setActive(debugHist[0]);
      }
    } catch {
      // non-blocking
    }
  }, [active]);

  useEffect(() => {
    void loadData();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleAnalyze = async (e: FormEvent) => {
    e.preventDefault();
    if (!errorMessage.trim()) return;
    setSubmitting(true);
    setError(null);
    try {
      const result = await apiFetch<DebugSession>("/debug/analyze", {
        method: "POST",
        body: JSON.stringify({
          error_message: errorMessage.trim(),
          code_snippet: codeSnippet.trim(),
          language,
          repo_id: repoId || null,
        }),
      });
      setActive(result);
      setHistory((prev) => [result, ...prev]);
      await refreshMe();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not analyze error.");
    } finally {
      setSubmitting(false);
    }
  };

  const handleCopy = async () => {
    if (!active?.suggested_code) return;
    await navigator.clipboard.writeText(active.suggested_code);
    setCopied(true);
    window.setTimeout(() => setCopied(false), 1500);
  };

  return (
    <div className="mx-auto max-w-6xl px-4 py-8 sm:px-6 animate-fade-in">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h1 className="flex items-center gap-2 text-2xl font-bold text-slate-900 dark:text-white">
            <Bug className="h-6 w-6 text-brand-600" />
            AI Debugging Mentor
          </h1>
          <p className="mt-1 text-sm text-slate-600 dark:text-slate-400">
            Paste any error message, stack trace, or failing snippet to uncover root causes and suggested fixes.
          </p>
        </div>

        {usage && (
          <div className="flex items-center gap-3 rounded-xl border border-slate-200 bg-white px-4 py-2.5 text-sm shadow-sm dark:border-slate-800 dark:bg-slate-900">
            <div>
              <span className="text-slate-500">Debug runs today: </span>
              <span className="font-semibold text-slate-900 dark:text-white">
                {usage.debug_runs_today ?? 0}
                {usage.debug_runs_limit !== null && usage.debug_runs_limit !== undefined ? ` / ${usage.debug_runs_limit}` : " (Unlimited)"}
              </span>
            </div>
            {usage.plan === "free" && (
              <Link to="/pricing" className="text-xs font-semibold text-brand-600 hover:underline dark:text-indigo-400">
                Upgrade
              </Link>
            )}
          </div>
        )}
      </div>

      <div className="mt-6 grid gap-6 lg:grid-cols-12">
        {/* Form */}
        <form onSubmit={(e) => void handleAnalyze(e)} className="space-y-4 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm dark:border-slate-800 dark:bg-slate-900 lg:col-span-5">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="text-xs font-semibold uppercase tracking-wider text-slate-500">Language</label>
              <select
                value={language}
                onChange={(e) => setLanguage(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 outline-none focus:border-brand-600 dark:border-slate-700 dark:bg-slate-950 dark:text-white"
              >
                <option value="javascript">JavaScript / Node</option>
                <option value="typescript">TypeScript / React</option>
                <option value="python">Python / FastAPI</option>
                <option value="sql">SQL / Postgres</option>
                <option value="java">Java</option>
                <option value="cpp">C++</option>
              </select>
            </div>
            <div>
              <label className="text-xs font-semibold uppercase tracking-wider text-slate-500">Repo Context</label>
              <select
                value={repoId}
                onChange={(e) => setRepoId(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 outline-none focus:border-brand-600 dark:border-slate-700 dark:bg-slate-950 dark:text-white"
              >
                <option value="">General</option>
                {repos.map((r) => (
                  <option key={r.id} value={r.id}>{r.title}</option>
                ))}
              </select>
            </div>
          </div>

          <div>
            <label className="text-xs font-semibold uppercase tracking-wider text-slate-500">Error / Traceback *</label>
            <textarea
              required
              rows={4}
              value={errorMessage}
              onChange={(e) => setErrorMessage(e.target.value)}
              placeholder="e.g., TypeError: Cannot read properties of undefined (reading 'id')"
              className="mt-1 w-full rounded-xl border border-slate-300 bg-white p-3 font-mono text-xs text-slate-900 outline-none focus:border-brand-600 focus:ring-2 focus:ring-brand-600/20 dark:border-slate-700 dark:bg-slate-950 dark:text-white"
            />
          </div>

          <div>
            <label className="text-xs font-semibold uppercase tracking-wider text-slate-500">Relevant Code (optional)</label>
            <textarea
              rows={6}
              value={codeSnippet}
              onChange={(e) => setCodeSnippet(e.target.value)}
              placeholder="Paste the failing function or file snippet..."
              className="mt-1 w-full rounded-xl border border-slate-300 bg-white p-3 font-mono text-xs text-slate-900 outline-none focus:border-brand-600 focus:ring-2 focus:ring-brand-600/20 dark:border-slate-700 dark:bg-slate-950 dark:text-white"
            />
          </div>

          {error && (
            <div className="flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 p-3 text-xs text-red-700 dark:border-red-900/60 dark:bg-red-950/40 dark:text-red-300">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
              <span>{error}</span>
            </div>
          )}

          <button
            type="submit"
            disabled={submitting}
            className="inline-flex w-full items-center justify-center gap-2 rounded-lg bg-brand-600 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-brand-700 disabled:opacity-60"
          >
            {submitting ? <Loader2 className="h-4 w-4 animate-spin" /> : <Sparkles className="h-4 w-4" />}
            {submitting ? "Diagnosing Error..." : "Analyze Root Cause & Fix"}
          </button>

          {history.length > 0 && (
            <div className="border-t border-slate-100 pt-4 dark:border-slate-800">
              <p className="text-xs font-bold uppercase tracking-wider text-slate-500">Recent Sessions</p>
              <div className="mt-2 max-h-48 space-y-1.5 overflow-auto">
                {history.map((item) => (
                  <button
                    key={item.id}
                    type="button"
                    onClick={() => setActive(item)}
                    className={`w-full rounded-lg border px-3 py-2 text-left text-xs transition ${
                      active?.id === item.id
                        ? "border-brand-600 bg-brand-50/50 dark:bg-brand-600/15"
                        : "border-slate-200 hover:bg-slate-50 dark:border-slate-800 dark:hover:bg-slate-800/50"
                    }`}
                  >
                    <p className="truncate font-mono font-semibold text-slate-800 dark:text-slate-200">{item.error_message}</p>
                    <p className="mt-0.5 flex items-center gap-1 text-[10px] text-slate-500">
                      <Clock className="h-3 w-3" />
                      {item.language} · {new Date(item.created_at).toLocaleDateString()}
                    </p>
                  </button>
                ))}
              </div>
            </div>
          )}
        </form>

        {/* Diagnosis */}
        <div className="lg:col-span-7">
          {!active ? (
            <div className="flex h-full min-h-[380px] flex-col items-center justify-center rounded-2xl border border-dashed border-slate-300 bg-white p-10 text-center dark:border-slate-800 dark:bg-slate-900">
              <ShieldAlert className="h-10 w-10 text-brand-600" />
              <h2 className="mt-3 text-base font-bold text-slate-900 dark:text-white">No diagnosis selected yet</h2>
              <p className="mt-1 max-w-sm text-sm text-slate-500 dark:text-slate-400">
                Submit an error traceback on the left to see its root cause, step-by-step fix, and prevention tips.
              </p>
            </div>
          ) : (
            <div className="space-y-4 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm dark:border-slate-800 dark:bg-slate-900">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className={`rounded-full px-2.5 py-0.5 text-xs font-bold uppercase ${SEV_COLOR[active.severity] ?? SEV_COLOR.medium}`}>
                  {active.severity} severity
                </span>
                <span className="text-xs font-medium text-slate-500">
                  {active.ai_mode === "gemini"
                    ? "Gemini AI Mentor"
                    : active.ai_mode === "claude"
                      ? "Claude AI Mentor"
                      : "Diagnostic Engine"} · {active.language}
                </span>
              </div>

              <div className="rounded-xl border border-rose-200 bg-rose-50/70 p-4 dark:border-rose-900/60 dark:bg-rose-950/30">
                <p className="text-xs font-bold uppercase text-rose-700 dark:text-rose-300">Root Cause</p>
                <p className="mt-1 text-sm font-semibold text-slate-900 dark:text-white">{active.root_cause}</p>
              </div>

              <div>
                <h2 className="text-xs font-bold uppercase tracking-wider text-slate-500">Explanation</h2>
                <p className="mt-1.5 whitespace-pre-wrap text-sm leading-relaxed text-slate-700 dark:text-slate-300">
                  {active.explanation}
                </p>
              </div>

              {active.suggested_code && (
                <div>
                  <div className="flex items-center justify-between">
                    <h2 className="text-xs font-bold uppercase tracking-wider text-slate-500">Suggested Corrected Code</h2>
                    <button
                      type="button"
                      onClick={() => void handleCopy()}
                      className="inline-flex items-center gap-1 rounded-md border border-slate-200 px-2.5 py-1 text-xs font-medium text-slate-600 hover:bg-slate-50 dark:border-slate-700 dark:text-slate-300"
                    >
                      {copied ? <Check className="h-3.5 w-3.5 text-emerald-600" /> : <ClipboardCopy className="h-3.5 w-3.5" />}
                      {copied ? "Copied" : "Copy"}
                    </button>
                  </div>
                  <pre className="mt-2 max-h-80 overflow-auto rounded-xl bg-slate-950 p-4 font-mono text-xs text-slate-100">
                    {active.suggested_code}
                  </pre>
                </div>
              )}

              {active.prevention_tips.length > 0 && (
                <div className="rounded-xl border border-emerald-200 bg-emerald-50/60 p-4 dark:border-emerald-900/60 dark:bg-emerald-950/30">
                  <p className="text-xs font-bold uppercase text-emerald-700 dark:text-emerald-300">Prevention Tips</p>
                  <ul className="mt-2 list-disc space-y-1 pl-4 text-sm text-emerald-950 dark:text-emerald-100">
                    {active.prevention_tips.map((tip, i) => (
                      <li key={i}>{tip}</li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
