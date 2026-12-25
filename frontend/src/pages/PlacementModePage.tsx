import {
  AlertCircle,
  ArrowLeft,
  Briefcase,
  Check,
  CheckCircle2,
  ClipboardCopy,
  Code2,
  Loader2,
  MessageSquareCode,
  RefreshCw,
  ShieldCheck,
  Target,
} from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ProGateBanner } from "../components/ProGateBanner";
import { RepoSubnav } from "../components/RepoSubnav";
import { useAuth } from "../context/AuthContext";
import { ApiError, apiFetch } from "../lib/api";
import type { PlacementPlan } from "../types/api";

export function PlacementModePage() {
  const { id } = useParams<{ id: string }>();
  const { usage } = useAuth();
  const isPro = usage?.plan === "pro";

  const [plan, setPlan] = useState<PlacementPlan | null>(null);
  const [targetRole, setTargetRole] = useState("Full-Stack Software Engineer");
  const [loading, setLoading] = useState(true);
  const [regenerating, setRegenerating] = useState(false);
  const [proBlocked, setProBlocked] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [copiedIdx, setCopiedIdx] = useState<string | null>(null);

  const loadPlan = useCallback(async () => {
    if (!id) return;
    setLoading(true);
    setError(null);
    try {
      const data = await apiFetch<PlacementPlan>(`/repos/${id}/placement`);
      setPlan(data);
      setTargetRole(data.target_role);
      setProBlocked(false);
    } catch (err) {
      if (err instanceof ApiError && err.code === "PRO_REQUIRED") setProBlocked(true);
      else setError(err instanceof ApiError ? err.message : "Could not load placement plan.");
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
    void loadPlan();
  }, [isPro, loadPlan]);

  const handleRegenerate = async () => {
    if (!id) return;
    setRegenerating(true);
    setError(null);
    try {
      const data = await apiFetch<PlacementPlan>(`/repos/${id}/placement`, {
        method: "POST",
        body: JSON.stringify({ target_role: targetRole.trim() || "Software Engineer" }),
      });
      setPlan(data);
    } catch (err) {
      if (err instanceof ApiError && err.code === "PRO_REQUIRED") setProBlocked(true);
      else setError(err instanceof ApiError ? err.message : "Could not regenerate placement plan.");
    } finally {
      setRegenerating(false);
    }
  };

  const copyText = async (text: string, key: string) => {
    await navigator.clipboard.writeText(text);
    setCopiedIdx(key);
    window.setTimeout(() => setCopiedIdx(null), 1600);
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
          <Briefcase className="h-6 w-6 text-brand-600" />
          Project-to-Placement Mode
        </h1>
        <p className="mt-1 text-sm text-slate-600 dark:text-slate-400">
          Turn your repository into resume bullets, interview pitches, targeted coding challenges, and a readiness scorecard.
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
            title="Unlock Project-to-Placement Mode"
            description="Convert any repository into a role-targeted placement kit: Project Readiness Score, grounded STAR resume bullets, 60s & 2min elevator pitches, coding challenges, and interview checklists."
          />
        </div>
      ) : error || !plan ? (
        <div className="mt-6 flex items-center gap-2 rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700 dark:border-red-900/60 dark:bg-red-950/40 dark:text-red-300">
          <AlertCircle className="h-4 w-4 shrink-0" />
          <span>{error || "Placement plan not available."}</span>
        </div>
      ) : (
        <div className="mt-6 space-y-6">
          {/* Role Target & Readiness Hero */}
          <div className="grid gap-5 lg:grid-cols-12">
            <div className="rounded-2xl bg-gradient-to-br from-brand-600 to-indigo-700 p-6 text-white shadow-md lg:col-span-5">
              <p className="text-xs font-semibold uppercase tracking-wider text-indigo-200">Project Readiness Score</p>
              <div className="mt-2 flex items-baseline gap-2">
                <span className="text-5xl font-extrabold">{plan.readiness_score}</span>
                <span className="text-lg text-indigo-200">/100</span>
              </div>
              <div className="mt-4 h-2.5 overflow-hidden rounded-full bg-white/20">
                <div
                  className="h-full rounded-full bg-white transition-all duration-500"
                  style={{ width: `${plan.readiness_score}%` }}
                />
              </div>

              <div className="mt-5 grid grid-cols-2 gap-2.5 text-xs">
                {Object.entries(plan.readiness_breakdown).map(([k, v]) => (
                  <div key={k} className="rounded-lg bg-white/10 p-2.5">
                    <p className="capitalize text-indigo-100">{k.replace("_", " ")}</p>
                    <p className="mt-0.5 text-base font-bold">{v}%</p>
                  </div>
                ))}
              </div>
            </div>

            <div className="flex flex-col justify-between rounded-2xl border border-slate-200 bg-white p-6 shadow-sm dark:border-slate-800 dark:bg-slate-900 lg:col-span-7">
              <div>
                <label className="text-xs font-semibold uppercase tracking-wider text-slate-500">Target Interview Role</label>
                <div className="mt-2 flex flex-col gap-2 sm:flex-row">
                  <input
                    type="text"
                    value={targetRole}
                    onChange={(e) => setTargetRole(e.target.value)}
                    placeholder="e.g., Backend Engineer, SDE-1, Full-Stack Developer"
                    className="flex-1 rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-sm text-slate-900 outline-none focus:border-brand-600 dark:border-slate-700 dark:bg-slate-950 dark:text-white"
                  />
                  <button
                    type="button"
                    disabled={regenerating}
                    onClick={() => void handleRegenerate()}
                    className="inline-flex items-center justify-center gap-1.5 rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-700 disabled:opacity-60"
                  >
                    {regenerating ? <Loader2 className="h-4 w-4 animate-spin" /> : <RefreshCw className="h-4 w-4" />}
                    Tailor Kit
                  </button>
                </div>

                {plan.weak_areas.length > 0 && (
                  <div className="mt-4">
                    <p className="text-xs font-semibold uppercase tracking-wider text-amber-600 dark:text-amber-400">
                      Priority Focus Areas
                    </p>
                    <div className="mt-2 flex flex-wrap gap-1.5">
                      {plan.weak_areas.map((w) => (
                        <span key={w} className="rounded-full bg-amber-50 px-2.5 py-1 text-xs font-medium text-amber-800 dark:bg-amber-950/50 dark:text-amber-300">
                          {w}
                        </span>
                      ))}
                    </div>
                  </div>
                )}
              </div>

              <div className="mt-5 flex flex-wrap gap-2 border-t border-slate-100 pt-4 dark:border-slate-800">
                <Link
                  to={`/repos/${id}/interview`}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3.5 py-2 text-xs font-semibold text-white hover:bg-slate-800 dark:bg-white dark:text-slate-900"
                >
                  <MessageSquareCode className="h-3.5 w-3.5" />
                  Launch Mock Interview
                </Link>
                <Link
                  to={`/repos/${id}/audit`}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:text-slate-200 dark:hover:bg-slate-800"
                >
                  <ShieldCheck className="h-3.5 w-3.5" />
                  View Codebase Audit
                </Link>
                <Link
                  to={`/repos/${id}/roadmap`}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:text-slate-200 dark:hover:bg-slate-800"
                >
                  <Target className="h-3.5 w-3.5" />
                  Open Learning Roadmap
                </Link>
              </div>
            </div>
          </div>

          {/* Elevator Pitches */}
          <div className="grid gap-5 md:grid-cols-2">
            {[
              { key: "p60", title: "60-Second Elevator Pitch", text: plan.elevator_pitch_60s },
              { key: "p2m", title: "2-Minute Deep-Dive Pitch", text: plan.elevator_pitch_2m },
            ].map((p) => (
              <div key={p.key} className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
                <div className="flex items-center justify-between gap-2">
                  <h2 className="text-sm font-bold text-slate-900 dark:text-white">{p.title}</h2>
                  <button
                    type="button"
                    onClick={() => void copyText(p.text, p.key)}
                    className="inline-flex items-center gap-1 rounded-md border border-slate-200 px-2.5 py-1 text-xs font-medium text-slate-600 hover:bg-slate-50 dark:border-slate-700 dark:text-slate-300"
                  >
                    {copiedIdx === p.key ? <Check className="h-3.5 w-3.5 text-emerald-600" /> : <ClipboardCopy className="h-3.5 w-3.5" />}
                    {copiedIdx === p.key ? "Copied" : "Copy"}
                  </button>
                </div>
                <p className="mt-3 text-sm leading-relaxed text-slate-700 dark:text-slate-300">{p.text}</p>
              </div>
            ))}
          </div>

          {/* Resume Bullets */}
          <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm dark:border-slate-800 dark:bg-slate-900">
            <div className="flex items-center justify-between gap-2">
              <h2 className="text-base font-bold text-slate-900 dark:text-white">Resume-Ready Bullet Points</h2>
              <button
                type="button"
                onClick={() => void copyText(plan.resume_bullets.map((b) => `• ${b}`).join("\n"), "bullets")}
                className="inline-flex items-center gap-1 rounded-md border border-slate-200 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:text-slate-300"
              >
                {copiedIdx === "bullets" ? <Check className="h-3.5 w-3.5 text-emerald-600" /> : <ClipboardCopy className="h-3.5 w-3.5" />}
                {copiedIdx === "bullets" ? "Copied all" : "Copy all"}
              </button>
            </div>
            <ul className="mt-4 space-y-2.5">
              {plan.resume_bullets.map((bullet, idx) => (
                <li key={idx} className="flex items-start gap-2.5 rounded-xl bg-slate-50 p-3.5 text-sm text-slate-700 dark:bg-slate-950 dark:text-slate-300">
                  <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-brand-600" />
                  <span>{bullet}</span>
                </li>
              ))}
            </ul>
          </div>

          {/* Coding Challenges & Checklist */}
          <div className="grid gap-5 lg:grid-cols-2">
            <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm dark:border-slate-800 dark:bg-slate-900">
              <h2 className="flex items-center gap-2 text-base font-bold text-slate-900 dark:text-white">
                <Code2 className="h-5 w-5 text-brand-600" />
                Targeted Coding Challenges
              </h2>
              <div className="mt-4 space-y-3">
                {plan.coding_challenges.map((ch, idx) => (
                  <div key={idx} className="rounded-xl border border-slate-200 p-4 dark:border-slate-800">
                    <div className="flex items-center justify-between gap-2">
                      <h3 className="text-sm font-bold text-slate-900 dark:text-white">{ch.title}</h3>
                      <span className="rounded-full bg-amber-50 px-2 py-0.5 text-[11px] font-semibold capitalize text-amber-700 dark:bg-amber-950/50 dark:text-amber-300">
                        {ch.difficulty}
                      </span>
                    </div>
                    <p className="mt-1.5 text-xs leading-relaxed text-slate-600 dark:text-slate-300">{ch.prompt}</p>
                    {ch.skills && ch.skills.length > 0 && (
                      <div className="mt-2 flex flex-wrap gap-1.5">
                        {ch.skills.map((s) => (
                          <span key={s} className="rounded bg-slate-100 px-2 py-0.5 text-[10px] font-medium text-slate-600 dark:bg-slate-800 dark:text-slate-300">
                            {s}
                          </span>
                        ))}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            </div>

            <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm dark:border-slate-800 dark:bg-slate-900">
              <h2 className="text-base font-bold text-slate-900 dark:text-white">Interview Readiness Checklist</h2>
              <div className="mt-4 space-y-2.5">
                {plan.interview_checklist.map((c, idx) => (
                  <div key={idx} className="flex items-start justify-between gap-3 rounded-xl border border-slate-200 p-3.5 dark:border-slate-800">
                    <div>
                      <p className="text-sm font-medium text-slate-800 dark:text-slate-200">{c.item}</p>
                      <p className="mt-0.5 text-xs text-slate-500">{c.category}</p>
                    </div>
                    <span className={`shrink-0 rounded-full px-2 py-0.5 text-[10px] font-bold uppercase ${
                      c.priority === "high"
                        ? "bg-rose-50 text-rose-700 dark:bg-rose-950/60 dark:text-rose-300"
                        : "bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300"
                    }`}>
                      {c.priority}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
