import Editor from "@monaco-editor/react";
import {
  AlertCircle,
  ArrowLeft,
  CheckCircle2,
  Eye,
  Lightbulb,
  Loader2,
  Play,
  RotateCcw,
  XCircle,
} from "lucide-react";
import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { useTheme } from "../context/ThemeContext";
import { ApiError, apiFetch } from "../lib/api";
import type { Exercise, RunExerciseResponse, StepRunResult } from "../types/api";

export function SandboxPage() {
  const { id } = useParams<{ id: string }>();
  const { theme } = useTheme();
  const { usage, refreshMe } = useAuth();

  const [exercise, setExercise] = useState<Exercise | null>(null);
  const [files, setFiles] = useState<Record<string, string>>({});
  const [activeFile, setActiveFile] = useState<string>("");
  const [results, setResults] = useState<StepRunResult[]>([]);
  const [allPassed, setAllPassed] = useState(false);

  const [loading, setLoading] = useState(true);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [hintLoading, setHintLoading] = useState<string | null>(null);
  const [referenceFiles, setReferenceFiles] = useState<Record<string, string> | null>(null);
  const [showReference, setShowReference] = useState(false);

  useEffect(() => {
    if (!id) return;
    let active = true;
    const load = async () => {
      setLoading(true);
      setError(null);
      try {
        const data = await apiFetch<Exercise>(`/exercises/${id}`);
        if (!active) return;
        setExercise(data);
        const initialFiles = data.latest_code ?? data.scaffold_files;
        setFiles(initialFiles);
        setActiveFile(Object.keys(initialFiles)[0] ?? "");
        setAllPassed(data.completed);
        if (data.latest_steps_passed.length > 0) {
          setResults(
            data.steps.map((s, idx) => ({
              step_id: s.id,
              order: s.order,
              title: s.title,
              passed: Boolean(data.latest_steps_passed[idx]),
              output: "",
              error: null,
            })),
          );
        }
      } catch (err) {
        if (active) setError(err instanceof ApiError ? err.message : "Could not load exercise.");
      } finally {
        if (active) setLoading(false);
      }
    };
    void load();
    return () => {
      active = false;
    };
  }, [id]);

  const handleRun = async () => {
    if (!id) return;
    setError(null);
    setRunning(true);
    try {
      const res = await apiFetch<RunExerciseResponse>(`/exercises/${id}/run`, {
        method: "POST",
        body: JSON.stringify({ files }),
      });
      setResults(res.results);
      setAllPassed(res.all_passed);
      await refreshMe();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not run tests.");
    } finally {
      setRunning(false);
    }
  };

  const handleUnlockHint = async (stepId: string, level: number) => {
    if (!id) return;
    setHintLoading(`${stepId}:${level}`);
    try {
      const res = await apiFetch<{ step_id: string; level: number; hint: string }>(`/exercises/${id}/hint`, {
        method: "POST",
        body: JSON.stringify({ step_id: stepId, level }),
      });
      setExercise((prev) => {
        if (!prev) return prev;
        return {
          ...prev,
          steps: prev.steps.map((step) => {
            if (step.id !== stepId) return step;
            const nextHints = [...step.unlocked_hints];
            nextHints[level - 1] = res.hint;
            return { ...step, unlocked_hints: nextHints };
          }),
        };
      });
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not load hint.");
    } finally {
      setHintLoading(null);
    }
  };

  const handleViewReference = async () => {
    if (!id) return;
    setError(null);
    try {
      const res = await apiFetch<{ exercise_id: string; reference_files: Record<string, string> }>(
        `/exercises/${id}/reference`,
      );
      setReferenceFiles(res.reference_files);
      setShowReference(true);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Complete all steps first to unlock the reference.");
    }
  };

  const handleReset = () => {
    if (!exercise) return;
    setFiles({ ...exercise.scaffold_files });
    setResults([]);
  };

  if (loading) {
    return (
      <div className="flex min-h-[70vh] items-center justify-center">
        <Loader2 className="h-8 w-8 animate-spin text-brand-600" />
      </div>
    );
  }

  if (!exercise) {
    return (
      <div className="mx-auto max-w-4xl px-4 py-12">
        <div className="rounded-xl border border-red-200 bg-red-50 p-5 text-sm text-red-700 dark:border-red-900/60 dark:bg-red-950/40 dark:text-red-300">
          {error || "Exercise not found."}
        </div>
      </div>
    );
  }

  const resultByStep = Object.fromEntries(results.map((r) => [r.step_id, r]));
  const fileNames = Object.keys(files);

  return (
    <div className="mx-auto max-w-7xl px-4 py-6 sm:px-6">
      {/* Header */}
      <div className="flex flex-col justify-between gap-4 border-b border-slate-200 pb-4 dark:border-slate-800 sm:flex-row sm:items-center">
        <div>
          <Link
            to={`/repos/${exercise.repo_id}`}
            className="inline-flex items-center gap-1 text-xs font-medium text-slate-500 hover:text-slate-900 dark:text-slate-400 dark:hover:text-white"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            {exercise.repo_title}
          </Link>
          <h1 className="mt-1 text-xl font-bold text-slate-900 dark:text-white">{exercise.title}</h1>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          {usage && (
            <span className="rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-600 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-300">
              Runs today: {usage.sandbox_runs_today}
              {usage.sandbox_runs_limit !== null ? ` / ${usage.sandbox_runs_limit}` : " (Unlimited)"}
            </span>
          )}

          <button
            type="button"
            onClick={handleReset}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 transition hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200 dark:hover:bg-slate-800"
          >
            <RotateCcw className="h-3.5 w-3.5" />
            Reset
          </button>

          {allPassed && (
            <button
              type="button"
              onClick={() => void handleViewReference()}
              className="inline-flex items-center gap-1.5 rounded-lg border border-emerald-300 bg-emerald-50 px-3 py-1.5 text-xs font-semibold text-emerald-700 transition hover:bg-emerald-100 dark:border-emerald-900 dark:bg-emerald-950/60 dark:text-emerald-300"
            >
              <Eye className="h-3.5 w-3.5" />
              Reference solution
            </button>
          )}

          <button
            type="button"
            disabled={running}
            onClick={() => void handleRun()}
            className="inline-flex items-center gap-1.5 rounded-lg bg-brand-600 px-4 py-1.5 text-xs font-semibold text-white shadow-sm transition hover:bg-brand-700 disabled:opacity-60"
          >
            {running ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Play className="h-3.5 w-3.5" />}
            {running ? "Running tests..." : "Run tests"}
          </button>
        </div>
      </div>

      {error && (
        <div className="mt-4 flex items-center gap-2 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700 dark:border-red-900/60 dark:bg-red-950/40 dark:text-red-300">
          <AlertCircle className="h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {/* Split Workspace */}
      <div className="mt-5 grid gap-5 lg:grid-cols-12">
        {/* Steps & Hints */}
        <div className="space-y-4 lg:col-span-5">
          {allPassed && (
            <div className="rounded-xl border border-emerald-200 bg-emerald-50 p-4 text-sm text-emerald-800 dark:border-emerald-900 dark:bg-emerald-950/40 dark:text-emerald-200">
              All steps passed! You can now inspect the reference solution above.
            </div>
          )}

          {exercise.steps.map((step) => {
            const stepResult = resultByStep[step.id];
            const nextHintLevel = step.unlocked_hints.length + 1;

            return (
              <div
                key={step.id}
                className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm dark:border-slate-800 dark:bg-slate-900"
              >
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <span className="text-xs font-semibold uppercase tracking-wider text-brand-600 dark:text-indigo-400">
                      Step {step.order}
                    </span>
                    <h2 className="text-sm font-bold text-slate-900 dark:text-white">{step.title}</h2>
                  </div>

                  {stepResult && (
                    stepResult.passed ? (
                      <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2.5 py-0.5 text-xs font-semibold text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300">
                        <CheckCircle2 className="h-3.5 w-3.5" />
                        Passed
                      </span>
                    ) : (
                      <span className="inline-flex items-center gap-1 rounded-full bg-red-50 px-2.5 py-0.5 text-xs font-semibold text-red-700 dark:bg-red-950/60 dark:text-red-300">
                        <XCircle className="h-3.5 w-3.5" />
                        Failed
                      </span>
                    )
                  )}
                </div>

                <p className="mt-2 text-sm text-slate-600 dark:text-slate-300">{step.instructions}</p>

                {stepResult && !stepResult.passed && stepResult.error && (
                  <pre className="mt-3 max-h-36 overflow-auto rounded-lg bg-red-950/90 p-3 font-mono text-xs text-red-200">
                    {stepResult.error}
                  </pre>
                )}

                {step.unlocked_hints.length > 0 && (
                  <div className="mt-3 space-y-2">
                    {step.unlocked_hints.map((hintText, idx) => (
                      <div
                        key={idx}
                        className="rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-900 dark:border-amber-900/60 dark:bg-amber-950/40 dark:text-amber-200"
                      >
                        <span className="font-semibold">Hint {idx + 1}: </span>
                        {hintText}
                      </div>
                    ))}
                  </div>
                )}

                {nextHintLevel <= step.hint_count && (
                  <button
                    type="button"
                    disabled={hintLoading === `${step.id}:${nextHintLevel}`}
                    onClick={() => void handleUnlockHint(step.id, nextHintLevel)}
                    className="mt-3 inline-flex items-center gap-1 text-xs font-semibold text-brand-600 hover:underline dark:text-indigo-400"
                  >
                    <Lightbulb className="h-3.5 w-3.5" />
                    Show hint ({nextHintLevel}/{step.hint_count})
                  </button>
                )}
              </div>
            );
          })}
        </div>

        {/* Monaco Code Editor */}
        <div className="lg:col-span-7">
          <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm dark:border-slate-800 dark:bg-slate-900">
            <div className="flex items-center gap-1 border-b border-slate-200 bg-slate-50 px-3 py-2 dark:border-slate-800 dark:bg-slate-950">
              {fileNames.map((name) => (
                <button
                  key={name}
                  type="button"
                  onClick={() => setActiveFile(name)}
                  className={`rounded-md px-3 py-1 font-mono text-xs font-medium transition ${
                    activeFile === name
                      ? "bg-white text-slate-900 shadow-sm dark:bg-slate-800 dark:text-white"
                      : "text-slate-500 hover:text-slate-800 dark:text-slate-400"
                  }`}
                >
                  {name}
                </button>
              ))}
            </div>

            <Editor
              height="540px"
              language={exercise.language === "javascript" ? "javascript" : "python"}
              theme={theme === "dark" ? "vs-dark" : "light"}
              value={files[activeFile] ?? ""}
              onChange={(val) => {
                setFiles((prev) => ({ ...prev, [activeFile]: val ?? "" }));
              }}
              options={{
                minimap: { enabled: false },
                fontSize: 14,
                tabSize: 2,
                scrollBeyondLastLine: false,
                automaticLayout: true,
              }}
            />
          </div>
        </div>
      </div>

      {/* Reference solution modal */}
      {showReference && referenceFiles && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/60 p-4">
          <div className="max-h-[85vh] w-full max-w-3xl overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-xl dark:border-slate-800 dark:bg-slate-900">
            <div className="flex items-center justify-between border-b border-slate-200 px-5 py-3.5 dark:border-slate-800">
              <h3 className="text-base font-bold text-slate-900 dark:text-white">Reference Solution</h3>
              <button
                type="button"
                onClick={() => setShowReference(false)}
                className="rounded-md px-2.5 py-1 text-xs font-semibold text-slate-500 hover:bg-slate-100 dark:hover:bg-slate-800"
              >
                Close
              </button>
            </div>
            <div className="max-h-[70vh] space-y-4 overflow-auto p-5">
              {Object.entries(referenceFiles).map(([fname, code]) => (
                <div key={fname}>
                  <p className="mb-1.5 font-mono text-xs font-semibold text-slate-500 dark:text-slate-400">{fname}</p>
                  <pre className="overflow-x-auto rounded-lg border border-slate-200 bg-slate-50 p-4 font-mono text-xs text-slate-800 dark:border-slate-800 dark:bg-slate-950 dark:text-slate-200">
                    {code}
                  </pre>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
