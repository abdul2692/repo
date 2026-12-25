import {
  AlertCircle,
  ArrowLeft,
  Award,
  CheckCircle2,
  Clock,
  FileCode2,
  Loader2,
  MessageSquareCode,
  Play,
  Send,
  Sparkles,
} from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ProGateBanner } from "../components/ProGateBanner";
import { RepoSubnav } from "../components/RepoSubnav";
import { useAuth } from "../context/AuthContext";
import { ApiError, apiFetch } from "../lib/api";
import type { MockInterview, MockInterviewListItem, MockTurn } from "../types/api";

export function MockInterviewPage() {
  const { id } = useParams<{ id: string }>();
  const { usage, refreshMe } = useAuth();
  const isPro = usage?.plan === "pro";

  const [history, setHistory] = useState<MockInterviewListItem[]>([]);
  const [activeSession, setActiveSession] = useState<MockInterview | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [proBlocked, setProBlocked] = useState(false);

  const [difficulty, setDifficulty] = useState<"easy" | "medium" | "hard">("medium");
  const [focus, setFocus] = useState<"mixed" | "architecture" | "features" | "debugging" | "system_design">("mixed");
  const [questionCount, setQuestionCount] = useState<number>(5);
  const [starting, setStarting] = useState(false);

  const [answerText, setAnswerText] = useState("");
  const [followUpText, setFollowUpText] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const loadHistory = useCallback(async () => {
    if (!id) return;
    setLoading(true);
    setError(null);
    try {
      const list = await apiFetch<MockInterviewListItem[]>(`/repos/${id}/mock-interviews`);
      setHistory(list);
      setProBlocked(false);
    } catch (err) {
      if (err instanceof ApiError && err.code === "PRO_REQUIRED") {
        setProBlocked(true);
      } else {
        setError(err instanceof ApiError ? err.message : "Could not load mock interviews.");
      }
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
    void loadHistory();
  }, [isPro, loadHistory]);

  const handleStart = async () => {
    if (!id) return;
    setStarting(true);
    setError(null);
    try {
      const session = await apiFetch<MockInterview>(`/repos/${id}/mock-interviews`, {
        method: "POST",
        body: JSON.stringify({ difficulty, focus, question_count: questionCount }),
      });
      setActiveSession(session);
      setAnswerText("");
      setFollowUpText("");
      await loadHistory();
    } catch (err) {
      if (err instanceof ApiError && err.code === "PRO_REQUIRED") setProBlocked(true);
      else setError(err instanceof ApiError ? err.message : "Could not start mock interview.");
    } finally {
      setStarting(false);
    }
  };

  const openSession = async (sessionId: string) => {
    setError(null);
    try {
      const s = await apiFetch<MockInterview>(`/mock-interviews/${sessionId}`);
      setActiveSession(s);
      setAnswerText("");
      setFollowUpText("");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not load session.");
    }
  };

  const handleSubmitAnswer = async (turn: MockTurn, isFollowUp: boolean) => {
    if (!activeSession) return;
    const text = (isFollowUp ? followUpText : answerText).trim();
    if (text.length < 5) {
      setError("Please write a slightly more detailed answer (at least 5 characters).");
      return;
    }
    setSubmitting(true);
    setError(null);
    try {
      const updated = await apiFetch<MockInterview>(`/mock-interviews/${activeSession.id}/answer`, {
        method: "POST",
        body: JSON.stringify({ turn_id: turn.id, answer: text, is_follow_up: isFollowUp }),
      });
      setActiveSession(updated);
      if (isFollowUp) setFollowUpText("");
      else setAnswerText("");
      await refreshMe();
      await loadHistory();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not submit answer.");
    } finally {
      setSubmitting(false);
    }
  };

  if (!id) return null;

  return (
    <div className="mx-auto max-w-6xl px-4 py-6 sm:px-6 animate-fade-in">
      <Link
        to={`/repos/${id}`}
        className="inline-flex items-center gap-1.5 text-sm font-medium text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-white"
      >
        <ArrowLeft className="h-4 w-4" />
        Back to Repository Overview
      </Link>

      <div className="mt-3">
        <h1 className="flex items-center gap-2 text-2xl font-bold text-slate-900 dark:text-white">
          <MessageSquareCode className="h-6 w-6 text-brand-600" />
          AI Mock Interviewer
        </h1>
        <p className="mt-1 text-sm text-slate-600 dark:text-slate-400">
          Practice realistic repository-specific technical interviews with follow-ups, rubric scoring, and actionable feedback.
        </p>
      </div>

      <RepoSubnav repoId={id} />

      {loading ? (
        <div className="flex min-h-[40vh] items-center justify-center">
          <Loader2 className="h-8 w-8 animate-spin text-brand-600" />
        </div>
      ) : proBlocked ? (
        <div className="mt-8">
          <ProGateBanner
            title="Unlock AI Mock Interviewer"
            description="Run repository-specific mock interviews with adaptive follow-up questions, rubric grading (Technical Accuracy, Code Grounding, Trade-offs, Clarity), and personalized weak-area feedback."
          />
        </div>
      ) : (
        <div className="mt-6 grid gap-6 lg:grid-cols-12">
          {/* Left: Start Config + History */}
          <div className="space-y-5 lg:col-span-4">
            <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
              <h2 className="text-sm font-bold text-slate-900 dark:text-white">Start New Session</h2>

              <div className="mt-4 space-y-3.5">
                <div>
                  <label className="text-xs font-semibold uppercase tracking-wider text-slate-500">Difficulty</label>
                  <div className="mt-1.5 grid grid-cols-3 gap-1.5">
                    {(["easy", "medium", "hard"] as const).map((lvl) => (
                      <button
                        key={lvl}
                        type="button"
                        onClick={() => setDifficulty(lvl)}
                        className={`rounded-lg border py-1.5 text-xs font-semibold capitalize transition ${
                          difficulty === lvl
                            ? "border-brand-600 bg-brand-600 text-white"
                            : "border-slate-200 text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
                        }`}
                      >
                        {lvl}
                      </button>
                    ))}
                  </div>
                </div>

                <div>
                  <label className="text-xs font-semibold uppercase tracking-wider text-slate-500">Focus Area</label>
                  <select
                    value={focus}
                    onChange={(e) => setFocus(e.target.value as typeof focus)}
                    className="mt-1.5 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 outline-none focus:border-brand-600 dark:border-slate-700 dark:bg-slate-950 dark:text-white"
                  >
                    <option value="mixed">Mixed (Full Interview)</option>
                    <option value="architecture">Architecture &amp; Flow</option>
                    <option value="features">Feature Deep-Dive</option>
                    <option value="debugging">Debugging &amp; Failure Modes</option>
                    <option value="system_design">System Design &amp; Scale</option>
                  </select>
                </div>

                <div>
                  <label className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                    Questions: {questionCount}
                  </label>
                  <input
                    type="range"
                    min={3}
                    max={8}
                    value={questionCount}
                    onChange={(e) => setQuestionCount(Number(e.target.value))}
                    className="mt-1.5 w-full accent-brand-600"
                  />
                </div>

                <button
                  type="button"
                  disabled={starting}
                  onClick={() => void handleStart()}
                  className="inline-flex w-full items-center justify-center gap-2 rounded-lg bg-brand-600 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-brand-700 disabled:opacity-60"
                >
                  {starting ? <Loader2 className="h-4 w-4 animate-spin" /> : <Play className="h-4 w-4" />}
                  {starting ? "Generating Interview..." : "Start Mock Interview"}
                </button>
              </div>
            </div>

            <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
              <h2 className="text-sm font-bold text-slate-900 dark:text-white">Past Sessions ({history.length})</h2>
              {history.length === 0 ? (
                <p className="mt-3 text-xs text-slate-500">No mock interviews completed yet for this repository.</p>
              ) : (
                <div className="mt-3 space-y-2">
                  {history.map((item) => (
                    <button
                      key={item.id}
                      type="button"
                      onClick={() => void openSession(item.id)}
                      className={`w-full rounded-xl border p-3 text-left transition ${
                        activeSession?.id === item.id
                          ? "border-brand-600 bg-brand-50/50 dark:bg-brand-600/15"
                          : "border-slate-200 hover:bg-slate-50 dark:border-slate-800 dark:hover:bg-slate-800/60"
                      }`}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-xs font-semibold capitalize text-slate-900 dark:text-white">
                          {item.difficulty} · {item.focus.replace("_", " ")}
                        </span>
                        {item.overall_score !== null ? (
                          <span className="rounded-full bg-emerald-50 px-2 py-0.5 text-xs font-bold text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300">
                            {item.overall_score}/100
                          </span>
                        ) : (
                          <span className="rounded-full bg-amber-50 px-2 py-0.5 text-xs font-semibold text-amber-700 dark:bg-amber-950/60 dark:text-amber-300">
                            In Progress
                          </span>
                        )}
                      </div>
                      <p className="mt-1 flex items-center gap-1 text-[11px] text-slate-500">
                        <Clock className="h-3 w-3" />
                        {new Date(item.created_at).toLocaleDateString()} · {item.total_questions} Qs
                      </p>
                    </button>
                  ))}
                </div>
              )}
            </div>
          </div>

          {/* Right: Active Interview Area */}
          <div className="lg:col-span-8">
            {error && (
              <div className="mb-4 flex items-center gap-2 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700 dark:border-red-900/60 dark:bg-red-950/40 dark:text-red-300">
                <AlertCircle className="h-4 w-4 shrink-0" />
                <span>{error}</span>
              </div>
            )}

            {!activeSession ? (
              <div className="rounded-2xl border border-dashed border-slate-300 bg-white p-12 text-center dark:border-slate-800 dark:bg-slate-900">
                <Sparkles className="mx-auto h-10 w-10 text-brand-600" />
                <h2 className="mt-3 text-lg font-bold text-slate-900 dark:text-white">Ready for your interview?</h2>
                <p className="mx-auto mt-1 max-w-md text-sm text-slate-500 dark:text-slate-400">
                  Pick a difficulty and focus area on the left, then click Start Mock Interview. Every question is grounded in this repository.
                </p>
              </div>
            ) : (
              <div className="space-y-4">
                {activeSession.status === "completed" && (
                  <div className="rounded-2xl border border-emerald-200 bg-emerald-50/70 p-6 dark:border-emerald-900/60 dark:bg-emerald-950/30">
                    <div className="flex flex-wrap items-center justify-between gap-3">
                      <div className="flex items-center gap-2">
                        <Award className="h-6 w-6 text-emerald-600 dark:text-emerald-400" />
                        <div>
                          <p className="text-xs font-semibold uppercase tracking-wider text-emerald-700 dark:text-emerald-300">
                            Interview Complete
                          </p>
                          <h2 className="text-lg font-bold text-slate-900 dark:text-white">
                            Final Score: {activeSession.overall_score}/100
                          </h2>
                        </div>
                      </div>
                      <span className="rounded-full bg-white px-3 py-1 text-xs font-semibold text-slate-600 shadow-sm dark:bg-slate-900 dark:text-slate-300">
                        {activeSession.ai_mode === "gemini"
                          ? "Gemini AI Graded"
                          : activeSession.ai_mode === "claude"
                            ? "Claude AI Graded"
                            : "Repo-Grounded Rubric"}
                      </span>
                    </div>
                    <p className="mt-3 text-sm text-slate-700 dark:text-slate-300">{activeSession.summary_feedback}</p>
                    <div className="mt-4 grid gap-3 sm:grid-cols-2">
                      {activeSession.strengths.length > 0 && (
                        <div className="rounded-xl bg-white/80 p-3 dark:bg-slate-900/70">
                          <p className="text-xs font-bold uppercase text-emerald-700 dark:text-emerald-400">Strengths</p>
                          <p className="mt-1 text-xs text-slate-700 dark:text-slate-300">{activeSession.strengths.join(" · ")}</p>
                        </div>
                      )}
                      {activeSession.weak_areas.length > 0 && (
                        <div className="rounded-xl bg-white/80 p-3 dark:bg-slate-900/70">
                          <p className="text-xs font-bold uppercase text-amber-700 dark:text-amber-400">Weak Areas</p>
                          <p className="mt-1 text-xs text-slate-700 dark:text-slate-300">{activeSession.weak_areas.join(" · ")}</p>
                        </div>
                      )}
                    </div>
                  </div>
                )}

                {activeSession.turns.map((turn) => {
                  const firstUnanswered = activeSession.turns.find((t) => !t.user_answer)?.id === turn.id;
                  const answered = Boolean(turn.user_answer);

                  return (
                    <div
                      key={turn.id}
                      className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="rounded-md bg-brand-50 px-2.5 py-0.5 text-xs font-semibold text-brand-700 dark:bg-brand-600/20 dark:text-indigo-300">
                            Q{turn.order} · {turn.topic}
                          </span>
                          {turn.source_file && (
                            <span className="inline-flex items-center gap-1 rounded-md bg-slate-100 px-2 py-0.5 font-mono text-[11px] text-slate-600 dark:bg-slate-800 dark:text-slate-300">
                              <FileCode2 className="h-3 w-3" />
                              {turn.source_file}
                            </span>
                          )}
                        </div>
                        {turn.score !== null && (
                          <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2.5 py-0.5 text-xs font-bold text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300">
                            <CheckCircle2 className="h-3.5 w-3.5" />
                            {turn.score}/100
                          </span>
                        )}
                      </div>

                      <p className="mt-3 text-base font-semibold text-slate-900 dark:text-white">{turn.question}</p>

                      {firstUnanswered && (
                        <div className="mt-4 space-y-2.5">
                          <textarea
                            rows={4}
                            value={answerText}
                            onChange={(e) => setAnswerText(e.target.value)}
                            placeholder="Explain your approach, referencing relevant files, edge cases, and trade-offs..."
                            className="w-full rounded-xl border border-slate-300 bg-white p-3 text-sm text-slate-900 outline-none focus:border-brand-600 focus:ring-2 focus:ring-brand-600/20 dark:border-slate-700 dark:bg-slate-950 dark:text-white"
                          />
                          <button
                            type="button"
                            disabled={submitting}
                            onClick={() => void handleSubmitAnswer(turn, false)}
                            className="inline-flex items-center gap-2 rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-700 disabled:opacity-60"
                          >
                            {submitting ? <Loader2 className="h-4 w-4 animate-spin" /> : <Send className="h-4 w-4" />}
                            Submit &amp; Evaluate Answer
                          </button>
                        </div>
                      )}

                      {answered && (
                        <div className="mt-4 space-y-3">
                          <div className="rounded-xl border border-slate-200 bg-slate-50 p-3.5 text-sm dark:border-slate-800 dark:bg-slate-950">
                            <p className="text-xs font-semibold uppercase text-slate-500">Your Answer</p>
                            <p className="mt-1 whitespace-pre-wrap text-slate-700 dark:text-slate-300">{turn.user_answer}</p>
                          </div>

                          {Object.keys(turn.rubric || {}).length > 0 && (
                            <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
                              {Object.entries(turn.rubric).map(([k, v]) => (
                                <div key={k} className="rounded-lg border border-slate-200 bg-white p-2.5 text-center dark:border-slate-800 dark:bg-slate-950">
                                  <p className="text-[10px] font-semibold uppercase text-slate-500">{k.replace("_", " ")}</p>
                                  <p className="mt-0.5 text-base font-bold text-slate-900 dark:text-white">{v}</p>
                                </div>
                              ))}
                            </div>
                          )}

                          {turn.feedback && (
                            <div className="rounded-xl border border-indigo-200 bg-brand-50/50 p-3.5 text-sm text-slate-700 dark:border-indigo-900/60 dark:bg-brand-600/10 dark:text-slate-300">
                              <p className="text-xs font-semibold uppercase text-brand-700 dark:text-indigo-300">Interviewer Feedback</p>
                              <p className="mt-1 whitespace-pre-wrap">{turn.feedback}</p>
                            </div>
                          )}

                          {turn.follow_up_question && !turn.follow_up_answer && (
                            <div className="rounded-xl border border-amber-200 bg-amber-50/60 p-4 dark:border-amber-900/60 dark:bg-amber-950/30">
                              <p className="text-xs font-bold uppercase text-amber-700 dark:text-amber-300">Follow-up Question</p>
                              <p className="mt-1 text-sm font-medium text-slate-900 dark:text-white">{turn.follow_up_question}</p>
                              <textarea
                                rows={2}
                                value={followUpText}
                                onChange={(e) => setFollowUpText(e.target.value)}
                                placeholder="Answer the follow-up to sharpen your score (optional)..."
                                className="mt-2.5 w-full rounded-lg border border-amber-300 bg-white p-2.5 text-sm text-slate-900 outline-none focus:border-amber-500 dark:border-amber-800 dark:bg-slate-950 dark:text-white"
                              />
                              <button
                                type="button"
                                disabled={submitting}
                                onClick={() => void handleSubmitAnswer(turn, true)}
                                className="mt-2 inline-flex items-center gap-1.5 rounded-lg bg-amber-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-amber-700 disabled:opacity-60"
                              >
                                <Send className="h-3.5 w-3.5" />
                                Answer Follow-up
                              </button>
                            </div>
                          )}

                          {turn.model_answer && (
                            <details className="rounded-xl border border-slate-200 p-3 dark:border-slate-800">
                              <summary className="cursor-pointer text-xs font-semibold text-brand-600 dark:text-indigo-400">
                                View Reference Answer
                              </summary>
                              <p className="mt-2 text-sm text-slate-600 dark:text-slate-300">{turn.model_answer}</p>
                            </details>
                          )}
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
