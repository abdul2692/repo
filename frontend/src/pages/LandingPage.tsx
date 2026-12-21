import { ArrowRight, Code2, FileCode2, GitBranch, HelpCircle, Play, Sparkles, Terminal } from "lucide-react";
import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { ApiError, apiFetch } from "../lib/api";
import type { Repo } from "../types/api";

export function LandingPage() {
  const { user, refreshMe } = useAuth();
  const navigate = useNavigate();
  const [urlInput, setUrlInput] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const startDemoOrUrl = async (sourceUrl: string) => {
    setError(null);
    if (!user) {
      navigate(`/auth?mode=signup&demo=${encodeURIComponent(sourceUrl)}`);
      return;
    }
    setSubmitting(true);
    try {
      const repo = await apiFetch<Repo>("/repos", {
        method: "POST",
        body: JSON.stringify({ source_url: sourceUrl }),
      });
      await refreshMe();
      navigate(`/repos/${repo.id}/progress`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not submit repository.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="mx-auto max-w-6xl px-4 py-12 sm:px-6 lg:py-16">
      <div className="mx-auto max-w-3xl text-center">
        <span className="inline-flex items-center gap-1.5 rounded-full border border-indigo-200 bg-brand-50 px-3 py-1 text-xs font-medium text-brand-700 dark:border-indigo-900 dark:bg-brand-600/15 dark:text-indigo-300">
          <Sparkles className="h-3.5 w-3.5" />
          Learn real codebases by reading, questioning &amp; rebuilding
        </span>

        <h1 className="mt-5 text-4xl font-bold tracking-tight text-slate-900 dark:text-white sm:text-5xl">
          Turn any repository into an interactive engineering lab
        </h1>
        <p className="mt-4 text-lg text-slate-600 dark:text-slate-300">
          Upload a GitHub URL or ZIP archive. RepoLearn maps its architecture and features,
          generates code-grounded interview questions, and lets you rebuild a core feature in an
          automated test sandbox.
        </p>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            if (!urlInput.trim()) return;
            void startDemoOrUrl(urlInput.trim());
          }}
          className="mt-8 flex flex-col gap-2.5 sm:flex-row sm:items-center sm:justify-center"
        >
          <div className="relative flex-1 sm:max-w-md">
            <GitBranch className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
            <input
              type="url"
              value={urlInput}
              onChange={(e) => setUrlInput(e.target.value)}
              placeholder="https://github.com/owner/repository"
              className="w-full rounded-lg border border-slate-300 bg-white py-2.5 pl-9 pr-3 text-sm text-slate-900 shadow-sm outline-none transition focus:border-brand-600 focus:ring-2 focus:ring-brand-600/20 dark:border-slate-700 dark:bg-slate-900 dark:text-white"
            />
          </div>
          <button
            type="submit"
            disabled={submitting}
            className="inline-flex items-center justify-center gap-1.5 rounded-lg bg-brand-600 px-5 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-brand-700 disabled:opacity-60"
          >
            {submitting ? "Starting..." : "Analyze repo"}
            <ArrowRight className="h-4 w-4" />
          </button>
        </form>

        {error && (
          <p className="mt-3 text-sm text-red-600 dark:text-red-400">{error}</p>
        )}

        <div className="mt-4 flex flex-wrap items-center justify-center gap-3 text-sm">
          <button
            type="button"
            disabled={submitting}
            onClick={() => void startDemoOrUrl("demo:express-notes-api")}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-4 py-2 font-medium text-slate-700 shadow-sm transition hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200 dark:hover:bg-slate-800"
          >
            <Play className="h-3.5 w-3.5 text-brand-600" />
            Try sample: express-notes-api
          </button>
          <Link
            to="/pricing"
            className="px-3 py-2 font-medium text-slate-600 transition hover:text-brand-600 dark:text-slate-300 dark:hover:text-indigo-400"
          >
            Compare Free vs Pro →
          </Link>
        </div>
      </div>

      <div className="mt-16 grid gap-6 md:grid-cols-3">
        <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm dark:border-slate-800 dark:bg-slate-900">
          <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-brand-50 text-brand-600 dark:bg-brand-600/20 dark:text-indigo-300">
            <FileCode2 className="h-5 w-5" />
          </div>
          <h2 className="mt-4 text-base font-semibold text-slate-900 dark:text-white">
            1. Architecture &amp; Features
          </h2>
          <p className="mt-2 text-sm leading-relaxed text-slate-600 dark:text-slate-300">
            Automatically parses functions and classes, traces the request flow, and groups the
            codebase into 3–10 concrete features.
          </p>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm dark:border-slate-800 dark:bg-slate-900">
          <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-brand-50 text-brand-600 dark:bg-brand-600/20 dark:text-indigo-300">
            <HelpCircle className="h-5 w-5" />
          </div>
          <h2 className="mt-4 text-base font-semibold text-slate-900 dark:text-white">
            2. Grounded Interview Q&amp;A
          </h2>
          <p className="mt-2 text-sm leading-relaxed text-slate-600 dark:text-slate-300">
            Conceptual, trade-off, debugging, and what-if questions verified by a second validation
            pass and linked to exact file lines.
          </p>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm dark:border-slate-800 dark:bg-slate-900">
          <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-brand-50 text-brand-600 dark:bg-brand-600/20 dark:text-indigo-300">
            <Terminal className="h-5 w-5" />
          </div>
          <h2 className="mt-4 text-base font-semibold text-slate-900 dark:text-white">
            3. Build-It Test Sandbox
          </h2>
          <p className="mt-2 text-sm leading-relaxed text-slate-600 dark:text-slate-300">
            Rebuild key modules like the Rate Limiter step-by-step in Monaco Editor with 3-tier
            hints, automated tests, and reference unlocks.
          </p>
        </div>
      </div>

      <div className="mt-12 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm dark:border-slate-800 dark:bg-slate-900 sm:p-8">
        <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
          <div>
            <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-brand-600 dark:text-indigo-400">
              <Code2 className="h-4 w-4" />
              Included Sample Project
            </div>
            <h3 className="mt-1 text-xl font-bold text-slate-900 dark:text-white">express-notes-api</h3>
            <p className="mt-1 text-sm text-slate-600 dark:text-slate-300">
              4 detected features · 6 validated Q&amp;As · 3-step Rate Limiter rebuild exercise
            </p>
          </div>
          <button
            type="button"
            onClick={() => void startDemoOrUrl("demo:express-notes-api")}
            className="inline-flex items-center justify-center gap-2 rounded-lg bg-brand-600 px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-brand-700"
          >
            Explore Sample Repo
            <ArrowRight className="h-4 w-4" />
          </button>
        </div>
        <div className="mt-5 rounded-lg border border-slate-200 bg-slate-50 px-4 py-3 font-mono text-xs text-slate-700 dark:border-slate-800 dark:bg-slate-950 dark:text-slate-300">
          request → rateLimiter → authMiddleware → routes → services → db
        </div>
      </div>
    </div>
  );
}
