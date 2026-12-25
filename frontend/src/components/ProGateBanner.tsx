import { ArrowRight, Lock, Sparkles } from "lucide-react";
import { Link } from "react-router-dom";

interface ProGateBannerProps {
  title: string;
  description: string;
  compact?: boolean;
}

export function ProGateBanner({ title, description, compact = false }: ProGateBannerProps) {
  if (compact) {
    return (
      <div className="flex flex-col justify-between gap-3 rounded-xl border border-indigo-200 bg-gradient-to-r from-brand-50 to-indigo-50/60 p-4 dark:border-indigo-900/70 dark:from-brand-600/15 dark:to-indigo-950/30 sm:flex-row sm:items-center">
        <div className="flex items-start gap-2.5">
          <Lock className="mt-0.5 h-4 w-4 shrink-0 text-brand-600 dark:text-indigo-400" />
          <div>
            <p className="text-sm font-semibold text-slate-900 dark:text-white">{title}</p>
            <p className="text-xs text-slate-600 dark:text-slate-300">{description}</p>
          </div>
        </div>
        <Link
          to="/pricing"
          className="inline-flex shrink-0 items-center justify-center gap-1.5 rounded-lg bg-brand-600 px-3.5 py-2 text-xs font-semibold text-white shadow-sm transition hover:bg-brand-700"
        >
          <Sparkles className="h-3.5 w-3.5" />
          Upgrade to Pro
        </Link>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-2xl rounded-2xl border border-indigo-200 bg-white p-8 text-center shadow-sm dark:border-indigo-900/70 dark:bg-slate-900 animate-fade-in">
      <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-brand-50 text-brand-600 dark:bg-brand-600/20 dark:text-indigo-300">
        <Lock className="h-6 w-6" />
      </div>
      <span className="mt-4 inline-flex items-center gap-1 rounded-full bg-brand-50 px-3 py-1 text-xs font-semibold text-brand-700 dark:bg-brand-600/20 dark:text-indigo-300">
        <Sparkles className="h-3 w-3" />
        RepoLearn Pro Feature
      </span>
      <h2 className="mt-3 text-xl font-bold text-slate-900 dark:text-white">{title}</h2>
      <p className="mx-auto mt-2 max-w-md text-sm leading-relaxed text-slate-600 dark:text-slate-400">{description}</p>
      <div className="mt-6 flex flex-wrap items-center justify-center gap-3">
        <Link
          to="/pricing"
          className="inline-flex items-center gap-1.5 rounded-lg bg-brand-600 px-5 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-brand-700"
        >
          Upgrade — ₹149/mo or ₹999/yr
          <ArrowRight className="h-4 w-4" />
        </Link>
      </div>
      <p className="mt-3 text-xs text-slate-500 dark:text-slate-400">
        Save 44% with Pro Yearly. Enforced securely via backend authorization.
      </p>
    </div>
  );
}
