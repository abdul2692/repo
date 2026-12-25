import { ArrowLeft, ChevronDown, ChevronUp, FileCode2, HelpCircle } from "lucide-react";
import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ProGateBanner } from "../components/ProGateBanner";
import { RepoSubnav } from "../components/RepoSubnav";
import { ApiError, apiFetch, apiFetchWithHeaders } from "../lib/api";
import type { Question, Repo } from "../types/api";

const QUESTION_TYPES = ["All", "Conceptual", "Trade-off", "Debugging", "What if"] as const;
const DIFFICULTIES = ["All", "Easy", "Medium", "Hard"] as const;

const DIFFICULTY_STYLES: Record<string, string> = {
  easy: "bg-emerald-50 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300",
  medium: "bg-amber-50 text-amber-700 dark:bg-amber-950/60 dark:text-amber-300",
  hard: "bg-rose-50 text-rose-700 dark:bg-rose-950/60 dark:text-rose-300",
};

export function QuestionsPage() {
  const { id } = useParams<{ id: string }>();
  const [repo, setRepo] = useState<Repo | null>(null);
  const [questions, setQuestions] = useState<Question[]>([]);
  const [totalCount, setTotalCount] = useState<number>(0);
  const [planLimited, setPlanLimited] = useState(false);
  const [typeFilter, setTypeFilter] = useState<string>("All");
  const [difficultyFilter, setDifficultyFilter] = useState<string>("All");
  const [openAnswers, setOpenAnswers] = useState<Record<string, boolean>>({});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!id) return;
    let active = true;
    const load = async () => {
      setLoading(true);
      setError(null);
      try {
        const params = new URLSearchParams();
        if (typeFilter !== "All") params.set("type", typeFilter.toLowerCase());
        if (difficultyFilter !== "All") params.set("difficulty", difficultyFilter.toLowerCase());
        const qs = params.toString() ? `?${params.toString()}` : "";

        const [repoData, questionsRes] = await Promise.all([
          apiFetch<Repo>(`/repos/${id}`),
          apiFetchWithHeaders<Question[]>(`/repos/${id}/questions${qs}`),
        ]);
        if (!active) return;
        setRepo(repoData);
        setQuestions(questionsRes.data);
        const totalHdr = Number(questionsRes.headers.get("X-Total-Count") || questionsRes.data.length);
        setTotalCount(Number.isFinite(totalHdr) ? totalHdr : questionsRes.data.length);
        setPlanLimited(questionsRes.headers.get("X-Plan-Limited") === "true");
      } catch (err) {
        if (active) setError(err instanceof ApiError ? err.message : "Could not load questions.");
      } finally {
        if (active) setLoading(false);
      }
    };
    void load();
    return () => {
      active = false;
    };
  }, [id, typeFilter, difficultyFilter]);

  const toggleAnswer = (qid: string) => {
    setOpenAnswers((prev) => ({ ...prev, [qid]: !prev[qid] }));
  };

  return (
    <div className="mx-auto max-w-5xl px-4 py-8 sm:px-6 animate-fade-in">
      <Link
        to={`/repos/${id}`}
        className="inline-flex items-center gap-1.5 text-sm font-medium text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-white"
      >
        <ArrowLeft className="h-4 w-4" />
        Back to {repo?.title ?? "Repository"}
      </Link>

      {id && <RepoSubnav repoId={id} />}

      <div className="mt-4 flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Code-Grounded Interview Q&amp;A</h1>
          <p className="mt-1 text-sm text-slate-600 dark:text-slate-400">
            Every question is validated against source files in {repo?.title ?? "this repository"}.
          </p>
        </div>
        <span className="text-sm font-medium text-slate-500 dark:text-slate-400">
          Showing {questions.length}{planLimited ? ` of ${totalCount}` : ""} question{questions.length === 1 ? "" : "s"}
        </span>
      </div>

      {/* Filters */}
      <div className="mt-6 flex flex-col gap-4 rounded-xl border border-slate-200 bg-white p-4 shadow-sm dark:border-slate-800 dark:bg-slate-900 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex flex-wrap items-center gap-1.5">
          <span className="mr-1 text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
            Type:
          </span>
          {QUESTION_TYPES.map((t) => (
            <button
              key={t}
              type="button"
              onClick={() => setTypeFilter(t)}
              className={`rounded-full px-3 py-1 text-xs font-semibold transition ${
                typeFilter === t
                  ? "bg-brand-600 text-white"
                  : "bg-slate-100 text-slate-700 hover:bg-slate-200 dark:bg-slate-800 dark:text-slate-300 dark:hover:bg-slate-700"
              }`}
            >
              {t}
            </button>
          ))}
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          <span className="mr-1 text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
            Difficulty:
          </span>
          {DIFFICULTIES.map((d) => (
            <button
              key={d}
              type="button"
              onClick={() => setDifficultyFilter(d)}
              className={`rounded-full px-3 py-1 text-xs font-semibold transition ${
                difficultyFilter === d
                  ? "bg-brand-600 text-white"
                  : "bg-slate-100 text-slate-700 hover:bg-slate-200 dark:bg-slate-800 dark:text-slate-300 dark:hover:bg-slate-700"
              }`}
            >
              {d}
            </button>
          ))}
        </div>
      </div>

      {loading ? (
        <div className="mt-6 space-y-4">
          {[1, 2, 3].map((i) => (
            <div key={i} className="h-28 animate-pulse rounded-xl bg-slate-200 dark:bg-slate-800" />
          ))}
        </div>
      ) : error ? (
        <div className="mt-6 rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700 dark:border-red-900/60 dark:bg-red-950/40 dark:text-red-300">
          {error}
        </div>
      ) : questions.length === 0 ? (
        <div className="mt-6 rounded-xl border border-dashed border-slate-300 bg-white p-10 text-center dark:border-slate-800 dark:bg-slate-900">
          <HelpCircle className="mx-auto h-9 w-9 text-slate-400" />
          <p className="mt-2 text-sm text-slate-600 dark:text-slate-400">
            No validated questions match the selected filters.
          </p>
        </div>
      ) : (
        <div className="mt-6 space-y-4">
          {questions.map((q) => {
            const isOpen = Boolean(openAnswers[q.id]);
            const sourceLoc =
              q.line_start && q.line_end
                ? `${q.source_file}:${q.line_start}-${q.line_end}`
                : q.source_file;

            return (
              <div
                key={q.id}
                className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="rounded-md bg-brand-50 px-2.5 py-0.5 text-xs font-semibold capitalize text-brand-700 dark:bg-brand-600/20 dark:text-indigo-300">
                      {q.type}
                    </span>
                    <span
                      className={`rounded-md px-2.5 py-0.5 text-xs font-semibold capitalize ${
                        DIFFICULTY_STYLES[q.difficulty] ?? "bg-slate-100 text-slate-700"
                      }`}
                    >
                      {q.difficulty}
                    </span>
                  </div>

                  <span className="inline-flex items-center gap-1 rounded-md bg-slate-100 px-2.5 py-0.5 font-mono text-xs text-slate-600 dark:bg-slate-800 dark:text-slate-300">
                    <FileCode2 className="h-3.5 w-3.5" />
                    {sourceLoc}
                  </span>
                </div>

                <h2 className="mt-3 text-base font-semibold text-slate-900 dark:text-white">{q.question}</h2>

                <div className="mt-4">
                  <button
                    type="button"
                    onClick={() => toggleAnswer(q.id)}
                    className="inline-flex items-center gap-1.5 text-xs font-semibold text-brand-600 hover:text-brand-700 dark:text-indigo-400"
                  >
                    {isOpen ? (
                      <>
                        Hide answer <ChevronUp className="h-3.5 w-3.5" />
                      </>
                    ) : (
                      <>
                        Show answer <ChevronDown className="h-3.5 w-3.5" />
                      </>
                    )}
                  </button>

                  {isOpen && (
                    <div className="mt-3 rounded-lg border border-slate-200 bg-slate-50 p-4 text-sm leading-relaxed text-slate-700 dark:border-slate-800 dark:bg-slate-950 dark:text-slate-300">
                      {q.answer}
                    </div>
                  )}
                </div>
              </div>
            );
          })}

          {planLimited && (
            <ProGateBanner
              compact
              title={`Free plan includes 5 interview questions per project (${totalCount - questions.length} more locked)`}
              description="Upgrade to Pro for unlimited Q&A banks plus the interactive AI Mock Interviewer with live follow-ups and rubric scoring."
            />
          )}
        </div>
      )}
    </div>
  );
}
