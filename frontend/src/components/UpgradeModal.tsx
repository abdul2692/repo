import { ArrowRight, Check, Lock, Sparkles, X } from "lucide-react";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { registerProRequiredHandler } from "../lib/api";

const FEATURE_LABELS: Record<string, string> = {
  interactive_architecture: "Interactive Architecture Map",
  mock_interviews: "AI Mock Interviewer",
  placement_mode: "Project-to-Placement Mode",
  codebase_audit: "Full Codebase Audit",
  pdf_export: "PDF Audit Report Export",
  full_roadmap: "Personalized Learning Roadmap",
  advanced_analytics: "Advanced Developer Analytics",
  deep_debug: "Unlimited AI Debugging Mentor",
};

interface UpgradeState {
  open: boolean;
  feature?: string;
  message?: string;
}

export function UpgradeModal() {
  const [state, setState] = useState<UpgradeState>({ open: false });

  useEffect(() => {
    registerProRequiredHandler(({ feature, message }) => {
      setState({ open: true, feature, message });
    });
  }, []);

  if (!state.open) return null;

  const featureTitle = state.feature ? FEATURE_LABELS[state.feature] ?? "RepoLearn Pro Feature" : "Upgrade to RepoLearn Pro";

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/65 p-4 backdrop-blur-sm animate-fade-in">
      <div className="relative w-full max-w-lg overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-2xl dark:border-slate-800 dark:bg-slate-900">
        <button
          type="button"
          onClick={() => setState({ open: false })}
          aria-label="Close upgrade modal"
          className="absolute right-4 top-4 rounded-lg p-1.5 text-slate-400 transition hover:bg-slate-100 hover:text-slate-700 dark:hover:bg-slate-800 dark:hover:text-slate-200"
        >
          <X className="h-4 w-4" />
        </button>

        <div className="bg-gradient-to-br from-brand-600 to-indigo-700 px-6 py-6 text-white">
          <div className="inline-flex items-center gap-1.5 rounded-full bg-white/15 px-3 py-1 text-xs font-semibold">
            <Lock className="h-3.5 w-3.5" />
            Pro Feature Locked
          </div>
          <h2 className="mt-3 text-xl font-bold">{featureTitle}</h2>
          <p className="mt-1.5 text-sm text-indigo-100">
            {state.message || "Unlock the complete AI developer learning and placement preparation suite."}
          </p>
        </div>

        <div className="p-6">
          <div className="grid grid-cols-2 gap-3">
            <div className="rounded-xl border border-slate-200 bg-slate-50 p-3.5 dark:border-slate-800 dark:bg-slate-950">
              <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">Pro Monthly</p>
              <p className="mt-1 text-2xl font-extrabold text-slate-900 dark:text-white">
                ₹149<span className="text-xs font-normal text-slate-500">/mo</span>
              </p>
            </div>
            <div className="rounded-xl border-2 border-brand-600 bg-brand-50/50 p-3.5 dark:bg-brand-600/10">
              <div className="flex items-center justify-between">
                <p className="text-xs font-semibold uppercase tracking-wider text-brand-700 dark:text-indigo-300">Pro Yearly</p>
                <span className="rounded-full bg-brand-600 px-2 py-0.5 text-[10px] font-bold text-white">SAVE 44%</span>
              </div>
              <p className="mt-1 text-2xl font-extrabold text-slate-900 dark:text-white">
                ₹999<span className="text-xs font-normal text-slate-500">/yr</span>
              </p>
            </div>
          </div>

          <ul className="mt-5 space-y-2 text-sm text-slate-700 dark:text-slate-300">
            {[
              "30 deep repository analyses per month",
              "Interactive Architecture Map & Codebase Audit + PDF export",
              "AI Mock Interviewer with follow-ups & rubric scoring",
              "Project-to-Placement Mode, roadmaps & weak-area analytics",
            ].map((item) => (
              <li key={item} className="flex items-center gap-2">
                <Check className="h-4 w-4 shrink-0 text-brand-600" />
                <span>{item}</span>
              </li>
            ))}
          </ul>

          <div className="mt-6 flex items-center justify-end gap-2.5">
            <button
              type="button"
              onClick={() => setState({ open: false })}
              className="rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium text-slate-700 transition hover:bg-slate-50 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
            >
              Maybe later
            </button>
            <Link
              to="/pricing"
              onClick={() => setState({ open: false })}
              className="inline-flex items-center gap-1.5 rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white shadow-sm transition hover:bg-brand-700"
            >
              <Sparkles className="h-4 w-4" />
              View Pro Plans
              <ArrowRight className="h-4 w-4" />
            </Link>
          </div>
        </div>
      </div>
    </div>
  );
}
