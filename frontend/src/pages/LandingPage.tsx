import {
  ArrowRight,
  BarChart3,
  Briefcase,
  Bug,
  Code2,
  GitBranch,
  HelpCircle,
  Map,
  MessageSquareCode,
  Play,
  ShieldCheck,
  Sparkles,
  Terminal,
} from "lucide-react";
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

  const features = [
    { icon: GitBranch, title: "Interactive Architecture Map", desc: "Explore frontend, backend, API routes, DB entities, imports, and dependencies visually." },
    { icon: MessageSquareCode, title: "AI Mock Interviewer", desc: "Repo-specific interviews with difficulty levels, follow-up questions, rubric scores & feedback." },
    { icon: Briefcase, title: "Project-to-Placement Mode", desc: "Convert any codebase into resume bullets, 60s/2m pitches, challenges & readiness scorecards." },
    { icon: Bug, title: "AI Debugging Mentor", desc: "Analyze errors and stack traces to uncover root causes, explanations & corrected code." },
    { icon: ShieldCheck, title: "Codebase Audit + PDF", desc: "Inspect security, quality, performance & tech debt with executive PDF report exports." },
    { icon: Map, title: "Personalized Roadmaps", desc: "Daily learning tasks, exercises, checkpoints & progress tracking tailored to your repo." },
    { icon: BarChart3, title: "Developer Analytics", desc: "Track interview score trends, topic mastery, completed challenges & weak areas." },
    { icon: Terminal, title: "Build-It Test Sandbox", desc: "Rebuild core modules step-by-step in Monaco Editor with 3-tier hints & automated tests." },
  ];

  return (
    <div className="mx-auto max-w-6xl px-4 py-12 sm:px-6 lg:py-16 animate-fade-in">
      <div className="mx-auto max-w-3xl text-center">
        <span className="inline-flex items-center gap-1.5 rounded-full border border-indigo-200 bg-brand-50 px-3 py-1 text-xs font-semibold text-brand-700 dark:border-indigo-900 dark:bg-brand-600/15 dark:text-indigo-300">
          <Sparkles className="h-3.5 w-3.5" />
          AI-Powered Developer Learning &amp; Interview Prep Platform
        </span>

        <h1 className="mt-5 text-4xl font-extrabold tracking-tight text-slate-900 dark:text-white sm:text-5xl">
          Turn any GitHub repo into your interview &amp; placement advantage
        </h1>
        <p className="mt-4 text-lg text-slate-600 dark:text-slate-300">
          Analyze real codebases with interactive architecture maps, AI mock interviews, debugging
          mentoring, security audits with PDF exports, personalized roadmaps, and hands-on rebuild sandboxes.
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

        {error && <p className="mt-3 text-sm text-red-600 dark:text-red-400">{error}</p>}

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
            className="px-3 py-2 font-semibold text-slate-600 transition hover:text-brand-600 dark:text-slate-300 dark:hover:text-indigo-400"
          >
            Free ₹0 · Pro ₹149/mo · ₹999/yr →
          </Link>
        </div>
      </div>

      {/* Platform Feature Grid */}
      <div className="mt-16 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {features.map((item) => {
          const Icon = item.icon;
          return (
            <div
              key={item.title}
              className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm transition hover:-translate-y-0.5 hover:border-brand-600/40 hover:shadow-md dark:border-slate-800 dark:bg-slate-900"
            >
              <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-brand-50 text-brand-600 dark:bg-brand-600/20 dark:text-indigo-300">
                <Icon className="h-4 w-4" />
              </div>
              <h2 className="mt-3.5 text-sm font-bold text-slate-900 dark:text-white">{item.title}</h2>
              <p className="mt-1.5 text-xs leading-relaxed text-slate-600 dark:text-slate-300">{item.desc}</p>
            </div>
          );
        })}
      </div>

      {/* Sample Repo Highlight */}
      <div className="mt-12 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm dark:border-slate-800 dark:bg-slate-900 sm:p-8">
        <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
          <div>
            <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-brand-600 dark:text-indigo-400">
              <Code2 className="h-4 w-4" />
              Included Sample Project
            </div>
            <h3 className="mt-1 text-xl font-bold text-slate-900 dark:text-white">express-notes-api</h3>
            <p className="mt-1 flex flex-wrap items-center gap-2 text-sm text-slate-600 dark:text-slate-300">
              <span>4 detected features</span>
              <span>·</span>
              <span className="inline-flex items-center gap-1"><HelpCircle className="h-3.5 w-3.5" /> 6 validated Q&amp;As</span>
              <span>·</span>
              <span>3-step Rate Limiter rebuild exercise</span>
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

      {/* Pricing Teaser */}
      <div className="mt-12 rounded-2xl bg-gradient-to-br from-brand-600 to-indigo-700 p-8 text-center text-white shadow-md">
        <h2 className="text-2xl font-bold">Ready to master real codebases and ace technical interviews?</h2>
        <p className="mx-auto mt-2 max-w-xl text-sm text-indigo-100">
          Start free with 2 repos/month and 5 interview Q&amp;As per project. Upgrade to Pro for ₹149/month or save 44% at ₹999/year.
        </p>
        <div className="mt-6 flex flex-wrap items-center justify-center gap-3">
          <Link
            to="/auth?mode=signup"
            className="rounded-lg bg-white px-5 py-2.5 text-sm font-semibold text-brand-700 shadow-sm transition hover:bg-indigo-50"
          >
            Get Started Free
          </Link>
          <Link
            to="/pricing"
            className="rounded-lg border border-white/30 bg-white/10 px-5 py-2.5 text-sm font-semibold text-white transition hover:bg-white/20"
          >
            Compare Free vs Pro
          </Link>
        </div>
      </div>
    </div>
  );
}
