import {
  ArrowLeft,
  ArrowRight,
  Briefcase,
  Code2,
  Cpu,
  FileCode2,
  GitBranch,
  HelpCircle,
  Layers,
  Lock,
  Map,
  MessageSquareCode,
  ShieldCheck,
  Terminal,
} from "lucide-react";
import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { RepoSubnav } from "../components/RepoSubnav";
import { useAuth } from "../context/AuthContext";
import { ApiError, apiFetchWithHeaders } from "../lib/api";
import type { Feature, Question, Repo } from "../types/api";

export function RepoOverviewPage() {
  const { id } = useParams<{ id: string }>();
  const { usage } = useAuth();
  const isPro = usage?.plan === "pro";

  const [repo, setRepo] = useState<Repo | null>(null);
  const [features, setFeatures] = useState<Feature[]>([]);
  const [questionCount, setQuestionCount] = useState<number>(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!id) return;
    let active = true;
    const load = async () => {
      setLoading(true);
      setError(null);
      try {
        const [repoRes, featuresRes, questionsRes] = await Promise.all([
          apiFetchWithHeaders<Repo>(`/repos/${id}`),
          apiFetchWithHeaders<Feature[]>(`/repos/${id}/features`),
          apiFetchWithHeaders<Question[]>(`/repos/${id}/questions`),
        ]);
        if (!active) return;
        setRepo(repoRes.data);
        setFeatures(featuresRes.data);
        const totalHeader = Number(questionsRes.headers.get("X-Total-Count") || questionsRes.data.length);
        setQuestionCount(Number.isFinite(totalHeader) ? totalHeader : questionsRes.data.length);
      } catch (err) {
        if (active) setError(err instanceof ApiError ? err.message : "Could not load repository overview.");
      } finally {
        if (active) setLoading(false);
      }
    };
    void load();
    return () => {
      active = false;
    };
  }, [id]);

  if (loading) {
    return (
      <div className="mx-auto max-w-6xl space-y-4 px-4 py-8 sm:px-6">
        <div className="h-36 animate-pulse rounded-2xl bg-slate-200 dark:bg-slate-800" />
        <div className="grid gap-4 sm:grid-cols-2">
          <div className="h-32 animate-pulse rounded-xl bg-slate-200 dark:bg-slate-800" />
          <div className="h-32 animate-pulse rounded-xl bg-slate-200 dark:bg-slate-800" />
        </div>
      </div>
    );
  }

  if (error || !repo) {
    return (
      <div className="mx-auto max-w-4xl px-4 py-12 sm:px-6">
        <div className="rounded-xl border border-red-200 bg-red-50 p-5 text-sm text-red-700 dark:border-red-900/60 dark:bg-red-950/40 dark:text-red-300">
          {error || "Repository not found."}
        </div>
      </div>
    );
  }

  const firstExerciseFeature = features.find((f) => Boolean(f.exercise_id));

  const suiteCards = [
    { to: `/repos/${repo.id}/architecture`, title: "Architecture Map", desc: "Explore layers, files, routes, DB & deps", icon: GitBranch, pro: true },
    { to: `/repos/${repo.id}/interview`, title: "AI Mock Interview", desc: "Follow-ups, rubric scores & feedback", icon: MessageSquareCode, pro: true },
    { to: `/repos/${repo.id}/placement`, title: "Placement Mode", desc: "Readiness score, resume bullets & pitch", icon: Briefcase, pro: true },
    { to: `/repos/${repo.id}/audit`, title: "Codebase Audit", desc: "Security, perf, debt & PDF export", icon: ShieldCheck, pro: true },
    { to: `/repos/${repo.id}/roadmap`, title: "Learning Roadmap", desc: "Day-by-day tasks & checkpoints", icon: Map, pro: false },
  ];

  return (
    <div className="mx-auto max-w-6xl px-4 py-8 sm:px-6 animate-fade-in">
      <Link
        to="/dashboard"
        className="inline-flex items-center gap-1.5 text-sm font-medium text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-white"
      >
        <ArrowLeft className="h-4 w-4" />
        Back to Dashboard
      </Link>

      <RepoSubnav repoId={repo.id} />

      <div className="mt-4 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm dark:border-slate-800 dark:bg-slate-900 sm:p-8">
        <div className="flex flex-col justify-between gap-4 lg:flex-row lg:items-start">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h1 className="text-2xl font-bold text-slate-900 dark:text-white sm:text-3xl">{repo.title}</h1>
              {repo.languages.map((lang) => (
                <span
                  key={lang}
                  className="rounded-full border border-indigo-200 bg-brand-50 px-2.5 py-0.5 text-xs font-semibold text-brand-700 dark:border-indigo-900 dark:bg-brand-600/20 dark:text-indigo-300"
                >
                  {lang}
                </span>
              ))}
              {repo.file_count > 0 && (
                <span className="text-xs font-medium text-slate-500 dark:text-slate-400">
                  {repo.file_count} files
                </span>
              )}
            </div>
            <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">{repo.source_url}</p>
            <p className="mt-4 max-w-3xl text-sm leading-relaxed text-slate-700 dark:text-slate-300">
              {repo.summary || "Repository summary is being generated."}
            </p>
          </div>

          <div className="flex flex-wrap gap-2.5">
            <Link
              to={`/repos/${repo.id}/questions`}
              className="inline-flex items-center gap-2 rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-semibold text-slate-800 shadow-sm transition hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-950 dark:text-slate-200 dark:hover:bg-slate-800"
            >
              <HelpCircle className="h-4 w-4 text-brand-600" />
              Interview Q&amp;A ({questionCount})
            </Link>
            {firstExerciseFeature?.exercise_id && (
              <Link
                to={`/exercises/${firstExerciseFeature.exercise_id}`}
                className="inline-flex items-center gap-2 rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white shadow-sm transition hover:bg-brand-700"
              >
                <Terminal className="h-4 w-4" />
                Build: {firstExerciseFeature.title}
              </Link>
            )}
          </div>
        </div>

        {repo.architecture && (
          <div className="mt-6 flex flex-col justify-between gap-3 rounded-xl border border-slate-200 bg-slate-50 p-4 dark:border-slate-800 dark:bg-slate-950 sm:flex-row sm:items-center">
            <div>
              <div className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                <Cpu className="h-3.5 w-3.5 text-brand-600" />
                Architecture Flow
              </div>
              <p className="mt-1.5 font-mono text-sm text-slate-800 dark:text-slate-200">{repo.architecture}</p>
            </div>
            <Link
              to={`/repos/${repo.id}/architecture`}
              className="inline-flex shrink-0 items-center gap-1.5 rounded-lg bg-white px-3 py-1.5 text-xs font-semibold text-brand-600 shadow-sm ring-1 ring-slate-200 transition hover:bg-brand-50 dark:bg-slate-900 dark:text-indigo-300 dark:ring-slate-700"
            >
              Open Interactive Map
              <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>
        )}
      </div>

      {/* Premium Engineering & Placement Suite */}
      <div className="mt-7 grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
        {suiteCards.map((card) => {
          const Icon = card.icon;
          return (
            <Link
              key={card.to}
              to={card.to}
              className="group rounded-xl border border-slate-200 bg-white p-4 shadow-sm transition hover:-translate-y-0.5 hover:border-brand-600/50 hover:shadow-md dark:border-slate-800 dark:bg-slate-900"
            >
              <div className="flex items-center justify-between">
                <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-brand-50 text-brand-600 dark:bg-brand-600/20 dark:text-indigo-300">
                  <Icon className="h-4 w-4" />
                </span>
                {card.pro && !isPro && (
                  <span className="inline-flex items-center gap-0.5 rounded-full bg-amber-50 px-2 py-0.5 text-[10px] font-bold text-amber-700 dark:bg-amber-950/60 dark:text-amber-300">
                    <Lock className="h-2.5 w-2.5" />
                    PRO
                  </span>
                )}
              </div>
              <h3 className="mt-3 text-sm font-bold text-slate-900 group-hover:text-brand-600 dark:text-white dark:group-hover:text-indigo-400">
                {card.title}
              </h3>
              <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">{card.desc}</p>
            </Link>
          );
        })}
      </div>

      <div className="mt-8">
        <div className="flex items-center gap-2">
          <Layers className="h-5 w-5 text-brand-600" />
          <h2 className="text-lg font-bold text-slate-900 dark:text-white">
            Detected Features ({features.length})
          </h2>
        </div>

        <div className="mt-4 grid gap-4 sm:grid-cols-2">
          {features.map((feat) => (
            <div
              key={feat.id}
              className="flex flex-col justify-between rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900"
            >
              <div>
                <div className="flex items-start justify-between gap-2">
                  <h3 className="text-base font-semibold text-slate-900 dark:text-white">{feat.title}</h3>
                  {feat.exercise_id && (
                    <span className="inline-flex items-center gap-1 rounded-full bg-indigo-50 px-2.5 py-0.5 text-xs font-semibold text-brand-700 dark:bg-brand-600/20 dark:text-indigo-300">
                      <Code2 className="h-3 w-3" />
                      Buildable
                    </span>
                  )}
                </div>
                <p className="mt-1.5 text-sm text-slate-600 dark:text-slate-300">{feat.description}</p>

                {feat.files_involved.length > 0 && (
                  <div className="mt-3 flex flex-wrap gap-1.5">
                    {feat.files_involved.map((file) => (
                      <span
                        key={file}
                        className="inline-flex items-center gap-1 rounded-md bg-slate-100 px-2 py-0.5 font-mono text-xs text-slate-700 dark:bg-slate-800 dark:text-slate-300"
                      >
                        <FileCode2 className="h-3 w-3 text-slate-400" />
                        {file}
                      </span>
                    ))}
                  </div>
                )}
              </div>

              <div className="mt-4 flex items-center justify-between border-t border-slate-100 pt-3 dark:border-slate-800">
                <Link
                  to={`/repos/${repo.id}/questions`}
                  className="text-xs font-semibold text-slate-600 hover:text-brand-600 dark:text-slate-400 dark:hover:text-indigo-400"
                >
                  View related Q&amp;A →
                </Link>
                {feat.exercise_id ? (
                  <Link
                    to={`/exercises/${feat.exercise_id}`}
                    className="inline-flex items-center gap-1.5 rounded-lg bg-brand-600 px-3 py-1.5 text-xs font-semibold text-white transition hover:bg-brand-700"
                  >
                    Rebuild in Sandbox
                    <ArrowRight className="h-3.5 w-3.5" />
                  </Link>
                ) : (
                  <span className="text-xs text-slate-400">Concept exploration</span>
                )}
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
