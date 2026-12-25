import {
  AlertTriangle,
  Award,
  BarChart3,
  Bug,
  CheckCircle2,
  FolderGit2,
  Loader2,
  Map,
  MessageSquareCode,
  Sparkles,
  TrendingUp,
} from "lucide-react";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { ProGateBanner } from "../components/ProGateBanner";
import { ApiError, apiFetch } from "../lib/api";
import type { AnalyticsOverview } from "../types/api";

export function AnalyticsPage() {
  const [data, setData] = useState<AnalyticsOverview | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    const load = async () => {
      setLoading(true);
      setError(null);
      try {
        const res = await apiFetch<AnalyticsOverview>("/analytics/overview");
        if (active) setData(res);
      } catch (err) {
        if (active) setError(err instanceof ApiError ? err.message : "Could not load analytics.");
      } finally {
        if (active) setLoading(false);
      }
    };
    void load();
    return () => {
      active = false;
    };
  }, []);

  if (loading) {
    return (
      <div className="flex min-h-[60vh] items-center justify-center">
        <Loader2 className="h-8 w-8 animate-spin text-brand-600" />
      </div>
    );
  }

  if (error || !data) {
    return (
      <div className="mx-auto max-w-5xl px-4 py-10 sm:px-6">
        <div className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700 dark:border-red-900/60 dark:bg-red-950/40 dark:text-red-300">
          {error || "Analytics unavailable."}
        </div>
      </div>
    );
  }

  const maxHistScore = Math.max(100, ...data.interview_history.map((h) => h.score || 0));

  return (
    <div className="mx-auto max-w-6xl px-4 py-8 sm:px-6 animate-fade-in">
      <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-end">
        <div>
          <h1 className="flex items-center gap-2 text-2xl font-bold text-slate-900 dark:text-white">
            <BarChart3 className="h-6 w-6 text-brand-600" />
            Developer Analytics
          </h1>
          <p className="mt-1 text-sm text-slate-600 dark:text-slate-400">
            Track interview performance, completed challenges, learning progress, and weak areas across all your repositories.
          </p>
        </div>
        <span className="rounded-full border border-indigo-200 bg-brand-50 px-3 py-1 text-xs font-bold uppercase text-brand-700 dark:border-indigo-900 dark:bg-brand-600/20 dark:text-indigo-300">
          {data.plan} Plan
        </span>
      </div>

      {/* KPI Cards */}
      <div className="mt-6 grid grid-cols-2 gap-4 lg:grid-cols-4">
        {[
          { label: "Overall Readiness", value: `${data.overall_readiness_score}%`, sub: `${data.ready_repos} ready repos`, icon: Award },
          { label: "Completed Exercises", value: `${data.completed_exercises}/${data.total_exercises}`, sub: `${data.sandbox_pass_rate}% pass rate`, icon: CheckCircle2 },
          { label: "Mock Interviews", value: `${data.mock_interviews_completed}`, sub: data.average_interview_score !== null ? `Avg ${data.average_interview_score}/100` : "Pro score tracking", icon: MessageSquareCode },
          { label: "Roadmap Progress", value: `${data.roadmap_tasks_completed}/${data.roadmap_tasks_total}`, sub: `${data.debug_sessions_count} debug sessions`, icon: Map },
        ].map((card) => {
          const Icon = card.icon;
          return (
            <div key={card.label} className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
              <div className="flex items-center justify-between">
                <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">{card.label}</p>
                <Icon className="h-4 w-4 text-brand-600" />
              </div>
              <p className="mt-2 text-2xl font-extrabold text-slate-900 dark:text-white">{card.value}</p>
              <p className="mt-0.5 text-xs text-slate-500">{card.sub}</p>
            </div>
          );
        })}
      </div>

      {data.is_locked ? (
        <div className="mt-8">
          <ProGateBanner
            title="Unlock Advanced Developer Analytics"
            description="See mock interview score trends over time, topic-by-topic mastery bars, weak-area detection, and per-repository placement readiness."
          />
        </div>
      ) : (
        <div className="mt-6 space-y-6">
          {/* Interview Trend & Weak Areas */}
          <div className="grid gap-6 lg:grid-cols-12">
            <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm dark:border-slate-800 dark:bg-slate-900 lg:col-span-7">
              <div className="flex items-center justify-between">
                <h2 className="flex items-center gap-2 text-base font-bold text-slate-900 dark:text-white">
                  <TrendingUp className="h-5 w-5 text-brand-600" />
                  Mock Interview Score History
                </h2>
                {data.latest_interview_score !== null && (
                  <span className="rounded-full bg-emerald-50 px-2.5 py-0.5 text-xs font-bold text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300">
                    Latest: {data.latest_interview_score}/100
                  </span>
                )}
              </div>

              {data.interview_history.length === 0 ? (
                <div className="py-12 text-center text-sm text-slate-500">
                  No completed mock interviews yet. Launch one from any repository page to build your trend line.
                </div>
              ) : (
                <div className="mt-6 flex h-48 items-end gap-2.5">
                  {data.interview_history.map((item) => {
                    const heightPct = Math.max(8, Math.round((item.score / maxHistScore) * 100));
                    return (
                      <div key={item.id} className="group flex flex-1 flex-col items-center gap-1.5">
                        <span className="text-[11px] font-bold text-slate-700 dark:text-slate-300">{Math.round(item.score)}</span>
                        <div className="relative flex h-36 w-full items-end overflow-hidden rounded-t-lg bg-slate-100 dark:bg-slate-800">
                          <div
                            title={`${item.repo_title} (${item.difficulty}): ${item.score}/100`}
                            className={`w-full rounded-t-lg transition-all ${
                              item.score >= 75 ? "bg-emerald-500" : item.score >= 55 ? "bg-brand-600" : "bg-amber-500"
                            }`}
                            style={{ height: `${heightPct}%` }}
                          />
                        </div>
                        <span className="truncate text-[10px] text-slate-500">{item.date.slice(5)}</span>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>

            <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm dark:border-slate-800 dark:bg-slate-900 lg:col-span-5">
              <h2 className="flex items-center gap-2 text-base font-bold text-slate-900 dark:text-white">
                <AlertTriangle className="h-5 w-5 text-amber-500" />
                Weak Areas to Improve
              </h2>
              {data.weak_areas.length === 0 ? (
                <p className="mt-6 text-sm text-slate-500">
                  No weak areas flagged yet. Complete mock interviews to surface targeted practice priorities.
                </p>
              ) : (
                <div className="mt-4 space-y-3">
                  {data.weak_areas.map((w) => (
                    <div key={w.topic} className="rounded-xl border border-amber-200 bg-amber-50/50 p-3.5 dark:border-amber-900/60 dark:bg-amber-950/20">
                      <div className="flex items-center justify-between gap-2">
                        <p className="text-sm font-bold text-slate-900 dark:text-white">{w.topic}</p>
                        <span className="text-xs font-bold text-amber-700 dark:text-amber-300">{w.score}/100</span>
                      </div>
                      <p className="mt-0.5 text-xs text-slate-600 dark:text-slate-300">{w.action}</p>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>

          {/* Topic Mastery & Repo Readiness */}
          <div className="grid gap-6 lg:grid-cols-2">
            <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm dark:border-slate-800 dark:bg-slate-900">
              <h2 className="text-base font-bold text-slate-900 dark:text-white">Topic Mastery</h2>
              {data.topic_mastery.length === 0 ? (
                <p className="mt-4 text-sm text-slate-500">Answer mock interview questions to populate topic mastery.</p>
              ) : (
                <div className="mt-4 space-y-3.5">
                  {data.topic_mastery.map((t) => (
                    <div key={t.topic}>
                      <div className="flex items-center justify-between text-xs font-semibold">
                        <span className="text-slate-800 dark:text-slate-200">{t.topic}</span>
                        <span className="text-slate-500">{t.average_score}/100 ({t.attempts} Q)</span>
                      </div>
                      <div className="mt-1.5 h-2 overflow-hidden rounded-full bg-slate-100 dark:bg-slate-800">
                        <div
                          className={`h-full rounded-full ${t.average_score >= 75 ? "bg-emerald-500" : t.average_score >= 55 ? "bg-brand-600" : "bg-amber-500"}`}
                          style={{ width: `${Math.min(100, t.average_score)}%` }}
                        />
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm dark:border-slate-800 dark:bg-slate-900">
              <h2 className="flex items-center gap-2 text-base font-bold text-slate-900 dark:text-white">
                <FolderGit2 className="h-5 w-5 text-brand-600" />
                Repository Readiness
              </h2>
              {data.repo_readiness.length === 0 ? (
                <p className="mt-4 text-sm text-slate-500">Analyze a repository to track its placement readiness.</p>
              ) : (
                <div className="mt-4 space-y-3">
                  {data.repo_readiness.map((r) => (
                    <Link
                      key={r.repo_id}
                      to={`/repos/${r.repo_id}/placement`}
                      className="block rounded-xl border border-slate-200 p-3.5 transition hover:border-brand-600/50 dark:border-slate-800"
                    >
                      <div className="flex items-center justify-between">
                        <span className="text-sm font-bold text-slate-900 dark:text-white">{r.repo_title}</span>
                        <span className="text-sm font-extrabold text-brand-600 dark:text-indigo-400">{r.readiness_score}%</span>
                      </div>
                      <div className="mt-2 h-1.5 overflow-hidden rounded-full bg-slate-100 dark:bg-slate-800">
                        <div className="h-full rounded-full bg-brand-600" style={{ width: `${r.readiness_score}%` }} />
                      </div>
                    </Link>
                  ))}
                </div>
              )}
            </div>
          </div>

          {/* Recommendations */}
          <div className="rounded-2xl border border-indigo-200 bg-brand-50/40 p-6 dark:border-indigo-900/60 dark:bg-brand-600/10">
            <h2 className="flex items-center gap-2 text-sm font-bold uppercase tracking-wider text-brand-700 dark:text-indigo-300">
              <Sparkles className="h-4 w-4" />
              Next Recommended Actions
            </h2>
            <ul className="mt-3 space-y-2 text-sm text-slate-700 dark:text-slate-200">
              {data.recommendations.map((rec, i) => (
                <li key={i} className="flex items-start gap-2">
                  <Bug className="mt-0.5 h-4 w-4 shrink-0 text-brand-600" />
                  <span>{rec}</span>
                </li>
              ))}
            </ul>
          </div>
        </div>
      )}
    </div>
  );
}
