import {
  AlertCircle,
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  Circle,
  Clock,
  FileCode2,
  Loader2,
  Map,
  RefreshCw,
} from "lucide-react";
import { useCallback, useEffect, useMemo, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ProGateBanner } from "../components/ProGateBanner";
import { RepoSubnav } from "../components/RepoSubnav";
import { ApiError, apiFetch } from "../lib/api";
import type { LearningRoadmap, RoadmapTask } from "../types/api";

const TYPE_BADGE: Record<string, string> = {
  concept: "bg-indigo-50 text-indigo-700 dark:bg-indigo-950/60 dark:text-indigo-300",
  code: "bg-emerald-50 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300",
  interview: "bg-violet-50 text-violet-700 dark:bg-violet-950/60 dark:text-violet-300",
  debug: "bg-amber-50 text-amber-700 dark:bg-amber-950/60 dark:text-amber-300",
  checkpoint: "bg-cyan-50 text-cyan-700 dark:bg-cyan-950/60 dark:text-cyan-300",
};

export function RoadmapPage() {
  const { id } = useParams<{ id: string }>();
  const [roadmap, setRoadmap] = useState<LearningRoadmap | null>(null);
  const [loading, setLoading] = useState(true);
  const [regenerating, setRegenerating] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [targetDays, setTargetDays] = useState(7);
  const [level, setLevel] = useState<"beginner" | "intermediate" | "advanced">("intermediate");

  const loadRoadmap = useCallback(async () => {
    if (!id) return;
    setLoading(true);
    setError(null);
    try {
      const data = await apiFetch<LearningRoadmap>(`/repos/${id}/roadmap`);
      setRoadmap(data);
      setTargetDays(data.target_days);
      setLevel(data.experience_level as typeof level);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not load learning roadmap.");
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => {
    void loadRoadmap();
  }, [loadRoadmap]);

  const handleToggleTask = async (task: RoadmapTask) => {
    try {
      const updated = await apiFetch<RoadmapTask>(`/roadmap/tasks/${task.id}`, {
        method: "PATCH",
        body: JSON.stringify({ completed: !task.completed }),
      });
      setRoadmap((prev) => {
        if (!prev) return prev;
        const tasks = prev.tasks.map((t) => (t.id === updated.id ? updated : t));
        const delta = updated.completed ? 1 : -1;
        const completed_tasks = Math.max(0, prev.completed_tasks + delta);
        return {
          ...prev,
          tasks,
          completed_tasks,
          progress_percent: prev.total_tasks > 0 ? Math.round((completed_tasks / prev.total_tasks) * 100) : 0,
        };
      });
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not update task.");
    }
  };

  const handleRegenerate = async () => {
    if (!id) return;
    setRegenerating(true);
    setError(null);
    try {
      const data = await apiFetch<LearningRoadmap>(`/repos/${id}/roadmap`, {
        method: "POST",
        body: JSON.stringify({ target_days: targetDays, experience_level: level }),
      });
      setRoadmap(data);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not regenerate roadmap.");
    } finally {
      setRegenerating(false);
    }
  };

  const groupedByDay = useMemo(() => {
    const groups: Record<number, RoadmapTask[]> = {};
    for (const t of roadmap?.tasks ?? []) {
      groups[t.day_number] = groups[t.day_number] ?? [];
      groups[t.day_number].push(t);
    }
    return Object.entries(groups).sort(([a], [b]) => Number(a) - Number(b));
  }, [roadmap]);

  if (!id) return null;

  return (
    <div className="mx-auto max-w-5xl px-4 py-6 sm:px-6 animate-fade-in">
      <Link
        to={`/repos/${id}`}
        className="inline-flex items-center gap-1.5 text-sm font-medium text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-white"
      >
        <ArrowLeft className="h-4 w-4" />
        Back to Repository Overview
      </Link>

      <div className="mt-3">
        <h1 className="flex items-center gap-2 text-2xl font-bold text-slate-900 dark:text-white">
          <Map className="h-6 w-6 text-brand-600" />
          Personalized Learning Roadmap
        </h1>
        <p className="mt-1 text-sm text-slate-600 dark:text-slate-400">
          Daily learning tasks, hands-on rebuild exercises, checkpoints, and progress tracking tailored to your repository.
        </p>
      </div>

      <RepoSubnav repoId={id} />

      {loading ? (
        <div className="flex min-h-[40vh] items-center justify-center">
          <Loader2 className="h-8 w-8 animate-spin text-brand-600" />
        </div>
      ) : error && !roadmap ? (
        <div className="mt-6 flex items-center gap-2 rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700 dark:border-red-900/60 dark:bg-red-950/40 dark:text-red-300">
          <AlertCircle className="h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      ) : roadmap ? (
        <div className="mt-6 space-y-5">
          {/* Progress & Customization Header */}
          <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm dark:border-slate-800 dark:bg-slate-900">
            <div className="flex flex-col justify-between gap-4 lg:flex-row lg:items-center">
              <div>
                <h2 className="text-lg font-bold text-slate-900 dark:text-white">{roadmap.title}</h2>
                <p className="mt-1 text-sm text-slate-600 dark:text-slate-400">{roadmap.summary}</p>
              </div>
              <div className="min-w-[190px] rounded-xl bg-slate-50 p-3.5 dark:bg-slate-950">
                <div className="flex items-center justify-between text-xs font-semibold">
                  <span className="text-slate-500">Progress</span>
                  <span className="text-brand-600 dark:text-indigo-400">{roadmap.progress_percent}%</span>
                </div>
                <div className="mt-2 h-2 overflow-hidden rounded-full bg-slate-200 dark:bg-slate-800">
                  <div className="h-full rounded-full bg-brand-600 transition-all" style={{ width: `${roadmap.progress_percent}%` }} />
                </div>
                <p className="mt-1.5 text-[11px] text-slate-500">
                  {roadmap.completed_tasks} of {roadmap.total_tasks} tasks completed
                </p>
              </div>
            </div>

            {!roadmap.is_locked && (
              <div className="mt-4 flex flex-wrap items-center gap-3 border-t border-slate-100 pt-4 dark:border-slate-800">
                <label className="text-xs font-semibold text-slate-500">
                  Days:
                  <select
                    value={targetDays}
                    onChange={(e) => setTargetDays(Number(e.target.value))}
                    className="ml-2 rounded-md border border-slate-300 bg-white px-2 py-1 text-xs text-slate-800 dark:border-slate-700 dark:bg-slate-950 dark:text-white"
                  >
                    {[5, 7, 14, 21].map((d) => (
                      <option key={d} value={d}>{d} days</option>
                    ))}
                  </select>
                </label>
                <label className="text-xs font-semibold text-slate-500">
                  Level:
                  <select
                    value={level}
                    onChange={(e) => setLevel(e.target.value as typeof level)}
                    className="ml-2 rounded-md border border-slate-300 bg-white px-2 py-1 text-xs text-slate-800 dark:border-slate-700 dark:bg-slate-950 dark:text-white"
                  >
                    <option value="beginner">Beginner</option>
                    <option value="intermediate">Intermediate</option>
                    <option value="advanced">Advanced</option>
                  </select>
                </label>
                <button
                  type="button"
                  disabled={regenerating}
                  onClick={() => void handleRegenerate()}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:text-slate-200 dark:hover:bg-slate-800"
                >
                  {regenerating ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <RefreshCw className="h-3.5 w-3.5" />}
                  Regenerate Plan
                </button>
              </div>
            )}
          </div>

          {error && (
            <div className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700 dark:border-red-900/60 dark:bg-red-950/40 dark:text-red-300">
              {error}
            </div>
          )}

          {groupedByDay.map(([day, tasks]) => (
            <div key={day} className="space-y-2.5">
              <h3 className="text-xs font-bold uppercase tracking-wider text-brand-600 dark:text-indigo-400">
                Day {day}
              </h3>
              {tasks.map((task) => (
                <div
                  key={task.id}
                  className={`flex items-start gap-3.5 rounded-xl border p-4 transition ${
                    task.completed
                      ? "border-emerald-200 bg-emerald-50/40 dark:border-emerald-900/50 dark:bg-emerald-950/20"
                      : "border-slate-200 bg-white shadow-sm dark:border-slate-800 dark:bg-slate-900"
                  }`}
                >
                  <button
                    type="button"
                    onClick={() => void handleToggleTask(task)}
                    aria-label={task.completed ? "Mark incomplete" : "Mark complete"}
                    className="mt-0.5 shrink-0 text-slate-400 transition hover:text-brand-600"
                  >
                    {task.completed ? (
                      <CheckCircle2 className="h-5 w-5 text-emerald-600 dark:text-emerald-400" />
                    ) : (
                      <Circle className="h-5 w-5" />
                    )}
                  </button>

                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <h4 className={`text-sm font-bold ${task.completed ? "text-slate-500 line-through" : "text-slate-900 dark:text-white"}`}>
                        {task.title}
                      </h4>
                      <div className="flex items-center gap-2">
                        <span className={`rounded-md px-2 py-0.5 text-[10px] font-bold uppercase ${TYPE_BADGE[task.task_type] ?? TYPE_BADGE.concept}`}>
                          {task.task_type}
                        </span>
                        <span className="inline-flex items-center gap-1 text-xs text-slate-500">
                          <Clock className="h-3 w-3" />
                          {task.estimated_minutes}m
                        </span>
                      </div>
                    </div>
                    <p className="mt-1 text-sm text-slate-600 dark:text-slate-300">{task.description}</p>
                    <div className="mt-2.5 flex flex-wrap items-center gap-2">
                      {task.related_files.map((f) => (
                        <span key={f} className="inline-flex items-center gap-1 rounded bg-slate-100 px-2 py-0.5 font-mono text-[11px] text-slate-600 dark:bg-slate-800 dark:text-slate-300">
                          <FileCode2 className="h-3 w-3" />
                          {f}
                        </span>
                      ))}
                      {task.linked_exercise_id && (
                        <Link
                          to={`/exercises/${task.linked_exercise_id}`}
                          className="inline-flex items-center gap-1 text-xs font-semibold text-brand-600 hover:underline dark:text-indigo-400"
                        >
                          Open Sandbox Exercise <ArrowRight className="h-3 w-3" />
                        </Link>
                      )}
                    </div>
                  </div>
                </div>
              ))}
            </div>
          ))}

          {roadmap.is_locked && (
            <ProGateBanner
              compact
              title={`Day 1 Preview — ${roadmap.total_tasks - roadmap.tasks.length} more task(s) locked`}
              description="Upgrade to Pro to unlock all daily tasks, customize duration & level, and track full repository mastery."
            />
          )}
        </div>
      ) : null}
    </div>
  );
}
