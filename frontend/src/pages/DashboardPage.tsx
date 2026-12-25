import {
  AlertCircle,
  ArrowRight,
  BarChart3,
  Bug,
  FolderGit2,
  GitBranch,
  Loader2,
  MessageSquareCode,
  Play,
  Trash2,
  Upload,
} from "lucide-react";
import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { ApiError, apiFetch } from "../lib/api";
import type { Repo } from "../types/api";

const STATUS_BADGE: Record<string, string> = {
  ready: "bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-950/50 dark:text-emerald-300 dark:border-emerald-900",
  failed: "bg-red-50 text-red-700 border-red-200 dark:bg-red-950/50 dark:text-red-300 dark:border-red-900",
};

export function DashboardPage() {
  const { usage, refreshMe } = useAuth();
  const navigate = useNavigate();

  const [repos, setRepos] = useState<Repo[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [inputMode, setInputMode] = useState<"url" | "zip">("url");
  const [sourceUrl, setSourceUrl] = useState("");
  const [zipFile, setZipFile] = useState<File | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [deletingId, setDeletingId] = useState<string | null>(null);

  const loadRepos = useCallback(async () => {
    setError(null);
    try {
      const list = await apiFetch<Repo[]>("/repos");
      setRepos(list);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load repositories.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadRepos();
  }, [loadRepos]);

  const handleAnalyze = async (e: FormEvent) => {
    e.preventDefault();
    setSubmitError(null);
    setSubmitting(true);
    try {
      let created: Repo;
      if (inputMode === "zip") {
        if (!zipFile) {
          setSubmitError("Select a .zip archive to upload.");
          setSubmitting(false);
          return;
        }
        const form = new FormData();
        form.append("file", zipFile);
        created = await apiFetch<Repo>("/repos", { method: "POST", body: form });
      } else {
        created = await apiFetch<Repo>("/repos", {
          method: "POST",
          body: JSON.stringify({ source_url: sourceUrl.trim() }),
        });
      }
      await refreshMe();
      navigate(`/repos/${created.id}/progress`);
    } catch (err) {
      setSubmitError(err instanceof ApiError ? err.message : "Could not start analysis.");
    } finally {
      setSubmitting(false);
    }
  };

  const handleLoadSample = async () => {
    setSubmitError(null);
    setSubmitting(true);
    try {
      const created = await apiFetch<Repo>("/repos", {
        method: "POST",
        body: JSON.stringify({ source_url: "demo:express-notes-api" }),
      });
      await refreshMe();
      navigate(`/repos/${created.id}/progress`);
    } catch (err) {
      setSubmitError(err instanceof ApiError ? err.message : "Could not load sample project.");
    } finally {
      setSubmitting(false);
    }
  };

  const handleDelete = async (repo: Repo) => {
    if (!window.confirm(`Delete "${repo.title}" and all derived features, questions, and exercises?`)) {
      return;
    }
    setDeletingId(repo.id);
    try {
      await apiFetch(`/repos/${repo.id}`, { method: "DELETE" });
      setRepos((prev) => prev.filter((item) => item.id !== repo.id));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not delete repository.");
    } finally {
      setDeletingId(null);
    }
  };

  return (
    <div className="mx-auto max-w-6xl px-4 py-8 sm:px-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Your Repositories</h1>
          <p className="mt-1 text-sm text-slate-600 dark:text-slate-400">
            Analyze a GitHub repository or ZIP archive, inspect features, and rebuild modules in the sandbox.
          </p>
        </div>

        {usage && (
          <div className="flex items-center gap-3 rounded-xl border border-slate-200 bg-white px-4 py-2.5 text-sm shadow-sm dark:border-slate-800 dark:bg-slate-900">
            <div>
              <span className="text-slate-500 dark:text-slate-400">Monthly repos: </span>
              <span className="font-semibold text-slate-900 dark:text-white">
                {usage.repos_this_month} / {usage.repos_limit}
              </span>
            </div>
            {usage.plan === "free" && (
              <Link to="/pricing" className="font-semibold text-brand-600 hover:underline dark:text-indigo-400">
                Upgrade
              </Link>
            )}
          </div>
        )}
      </div>

      {/* Quick workspace shortcuts */}
      <div className="mt-5 grid gap-3 sm:grid-cols-3">
        <Link
          to="/debug"
          className="flex items-center gap-3 rounded-xl border border-slate-200 bg-white p-3.5 shadow-sm transition hover:border-brand-600/40 dark:border-slate-800 dark:bg-slate-900"
        >
          <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-brand-50 text-brand-600 dark:bg-brand-600/20 dark:text-indigo-300">
            <Bug className="h-4 w-4" />
          </span>
          <div>
            <p className="text-sm font-bold text-slate-900 dark:text-white">AI Debugging Mentor</p>
            <p className="text-xs text-slate-500">
              {usage?.debug_runs_today ?? 0}
              {usage?.debug_runs_limit !== null && usage?.debug_runs_limit !== undefined ? `/${usage.debug_runs_limit}` : ""} runs today
            </p>
          </div>
        </Link>

        <Link
          to="/analytics"
          className="flex items-center gap-3 rounded-xl border border-slate-200 bg-white p-3.5 shadow-sm transition hover:border-brand-600/40 dark:border-slate-800 dark:bg-slate-900"
        >
          <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-brand-50 text-brand-600 dark:bg-brand-600/20 dark:text-indigo-300">
            <BarChart3 className="h-4 w-4" />
          </span>
          <div>
            <p className="text-sm font-bold text-slate-900 dark:text-white">Developer Analytics</p>
            <p className="text-xs text-slate-500">{usage?.mock_interviews_completed ?? 0} mock interviews done</p>
          </div>
        </Link>

        <Link
          to="/pricing"
          className="flex items-center justify-between gap-3 rounded-xl border border-indigo-200 bg-brand-50/50 p-3.5 shadow-sm transition hover:border-brand-600/60 dark:border-indigo-900/60 dark:bg-brand-600/10"
        >
          <div>
            <p className="text-sm font-bold text-brand-700 dark:text-indigo-300">
              {usage?.plan === "pro" ? "Pro Plan Active" : "Upgrade to Pro"}
            </p>
            <p className="text-xs text-slate-600 dark:text-slate-400">
              {usage?.plan === "pro" ? "30 repos/mo & all AI tools" : "₹149/mo or ₹999/yr (Save 44%)"}
            </p>
          </div>
          <ArrowRight className="h-4 w-4 text-brand-600 dark:text-indigo-400" />
        </Link>
      </div>

      {/* Add repository card */}
      <div className="mt-6 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm dark:border-slate-800 dark:bg-slate-900">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="inline-flex rounded-lg bg-slate-100 p-1 dark:bg-slate-800">
            <button
              type="button"
              onClick={() => setInputMode("url")}
              className={`rounded-md px-3 py-1.5 text-xs font-semibold transition ${
                inputMode === "url"
                  ? "bg-white text-slate-900 shadow-sm dark:bg-slate-950 dark:text-white"
                  : "text-slate-600 dark:text-slate-300"
              }`}
            >
              GitHub URL
            </button>
            <button
              type="button"
              onClick={() => setInputMode("zip")}
              className={`rounded-md px-3 py-1.5 text-xs font-semibold transition ${
                inputMode === "zip"
                  ? "bg-white text-slate-900 shadow-sm dark:bg-slate-950 dark:text-white"
                  : "text-slate-600 dark:text-slate-300"
              }`}
            >
              ZIP Upload (max 50 MB)
            </button>
          </div>

          <button
            type="button"
            disabled={submitting}
            onClick={() => void handleLoadSample()}
            className="inline-flex items-center gap-1.5 rounded-lg border border-indigo-200 bg-brand-50 px-3 py-1.5 text-xs font-semibold text-brand-700 transition hover:bg-indigo-100 dark:border-indigo-900 dark:bg-brand-600/20 dark:text-indigo-300"
          >
            <Play className="h-3.5 w-3.5" />
            Load sample: express-notes-api
          </button>
        </div>

        <form onSubmit={(e) => void handleAnalyze(e)} className="mt-4 flex flex-col gap-3 sm:flex-row">
          {inputMode === "url" ? (
            <input
              type="url"
              required
              value={sourceUrl}
              onChange={(e) => setSourceUrl(e.target.value)}
              placeholder="https://github.com/owner/repo"
              className="flex-1 rounded-lg border border-slate-300 bg-white px-3.5 py-2.5 text-sm text-slate-900 outline-none focus:border-brand-600 focus:ring-2 focus:ring-brand-600/20 dark:border-slate-700 dark:bg-slate-950 dark:text-white"
            />
          ) : (
            <label className="flex flex-1 cursor-pointer items-center gap-2 rounded-lg border border-dashed border-slate-300 bg-slate-50 px-4 py-2.5 text-sm text-slate-600 hover:border-brand-600 dark:border-slate-700 dark:bg-slate-950 dark:text-slate-300">
              <Upload className="h-4 w-4 text-brand-600" />
              <span>{zipFile ? zipFile.name : "Choose a .zip repository archive..."}</span>
              <input
                type="file"
                accept=".zip,application/zip"
                onChange={(e) => setZipFile(e.target.files?.[0] ?? null)}
                className="hidden"
              />
            </label>
          )}

          <button
            type="submit"
            disabled={submitting}
            className="inline-flex items-center justify-center gap-2 rounded-lg bg-brand-600 px-5 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-brand-700 disabled:opacity-60"
          >
            {submitting ? <Loader2 className="h-4 w-4 animate-spin" /> : null}
            Analyze Repository
          </button>
        </form>

        {submitError && (
          <div className="mt-3 flex items-center gap-2 text-sm text-red-600 dark:text-red-400">
            <AlertCircle className="h-4 w-4 shrink-0" />
            <span>{submitError}</span>
          </div>
        )}
      </div>

      {/* Repo list */}
      <div className="mt-8">
        {loading ? (
          <div className="grid gap-4 sm:grid-cols-2">
            {[1, 2].map((item) => (
              <div
                key={item}
                className="h-36 animate-pulse rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900"
              />
            ))}
          </div>
        ) : error ? (
          <div className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700 dark:border-red-900/60 dark:bg-red-950/40 dark:text-red-300">
            {error}
          </div>
        ) : repos.length === 0 ? (
          <div className="rounded-2xl border border-dashed border-slate-300 bg-white p-10 text-center dark:border-slate-800 dark:bg-slate-900">
            <FolderGit2 className="mx-auto h-10 w-10 text-slate-400" />
            <h2 className="mt-3 text-base font-semibold text-slate-900 dark:text-white">No repositories yet</h2>
            <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
              Paste a GitHub repository URL above or try the express-notes-api sample project.
            </p>
          </div>
        ) : (
          <div className="grid gap-4 sm:grid-cols-2">
            {repos.map((repo) => {
              const badgeStyle =
                STATUS_BADGE[repo.status] ??
                "bg-amber-50 text-amber-700 border-amber-200 dark:bg-amber-950/50 dark:text-amber-300 dark:border-amber-900";
              const targetHref = repo.status === "ready" ? `/repos/${repo.id}` : `/repos/${repo.id}/progress`;

              return (
                <div
                  key={repo.id}
                  className="flex flex-col justify-between rounded-xl border border-slate-200 bg-white p-5 shadow-sm transition hover:border-brand-600/40 dark:border-slate-800 dark:bg-slate-900"
                >
                  <div>
                    <div className="flex items-start justify-between gap-2">
                      <Link
                        to={targetHref}
                        className="text-base font-bold text-slate-900 hover:text-brand-600 dark:text-white dark:hover:text-indigo-400"
                      >
                        {repo.title}
                      </Link>
                      <span className={`rounded-full border px-2.5 py-0.5 text-xs font-semibold capitalize ${badgeStyle}`}>
                        {repo.status}
                      </span>
                    </div>
                    <p className="mt-1 truncate text-xs text-slate-500 dark:text-slate-400">{repo.source_url}</p>
                    {repo.summary && (
                      <p className="mt-2.5 line-clamp-2 text-sm text-slate-600 dark:text-slate-300">{repo.summary}</p>
                    )}
                    {repo.error_message && (
                      <p className="mt-2 text-xs text-red-600 dark:text-red-400">{repo.error_message}</p>
                    )}
                  </div>

                  <div className="mt-4 flex items-center justify-between border-t border-slate-100 pt-3 dark:border-slate-800">
                    <div className="flex flex-wrap items-center gap-1.5">
                      {repo.languages.map((lang) => (
                        <span
                          key={lang}
                          className="rounded-md bg-slate-100 px-2 py-0.5 text-xs font-medium text-slate-700 dark:bg-slate-800 dark:text-slate-300"
                        >
                          {lang}
                        </span>
                      ))}
                      {repo.status === "ready" && (
                        <>
                          <Link
                            to={`/repos/${repo.id}/architecture`}
                            title="Interactive Architecture Map"
                            className="inline-flex items-center gap-1 rounded-md border border-slate-200 px-2 py-0.5 text-[11px] font-medium text-slate-600 hover:border-brand-600/40 hover:text-brand-600 dark:border-slate-700 dark:text-slate-300"
                          >
                            <GitBranch className="h-3 w-3" />
                            Map
                          </Link>
                          <Link
                            to={`/repos/${repo.id}/interview`}
                            title="AI Mock Interview"
                            className="inline-flex items-center gap-1 rounded-md border border-slate-200 px-2 py-0.5 text-[11px] font-medium text-slate-600 hover:border-brand-600/40 hover:text-brand-600 dark:border-slate-700 dark:text-slate-300"
                          >
                            <MessageSquareCode className="h-3 w-3" />
                            Interview
                          </Link>
                        </>
                      )}
                    </div>

                    <div className="flex items-center gap-2">
                      <button
                        type="button"
                        disabled={deletingId === repo.id}
                        onClick={() => void handleDelete(repo)}
                        aria-label={`Delete ${repo.title}`}
                        className="inline-flex h-8 w-8 items-center justify-center rounded-md text-slate-400 transition hover:bg-red-50 hover:text-red-600 dark:hover:bg-red-950/40 dark:hover:text-red-400"
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
                      <Link
                        to={targetHref}
                        className="inline-flex items-center gap-1 rounded-md bg-brand-600 px-3 py-1.5 text-xs font-semibold text-white transition hover:bg-brand-700"
                      >
                        {repo.status === "ready" ? "Open" : "Progress"}
                        <ArrowRight className="h-3.5 w-3.5" />
                      </Link>
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
}
