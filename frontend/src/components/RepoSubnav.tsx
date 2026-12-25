import {
  Briefcase,
  GitBranch,
  HelpCircle,
  LayoutGrid,
  Lock,
  Map,
  MessageSquareCode,
  ShieldCheck,
} from "lucide-react";
import { NavLink } from "react-router-dom";
import { useAuth } from "../context/AuthContext";

interface RepoSubnavProps {
  repoId: string;
}

export function RepoSubnav({ repoId }: RepoSubnavProps) {
  const { usage } = useAuth();
  const isPro = usage?.plan === "pro";

  const tabs = [
    { to: `/repos/${repoId}`, label: "Overview", icon: LayoutGrid, end: true, pro: false },
    { to: `/repos/${repoId}/architecture`, label: "Architecture Map", icon: GitBranch, end: false, pro: true },
    { to: `/repos/${repoId}/interview`, label: "AI Mock Interview", icon: MessageSquareCode, end: false, pro: true },
    { to: `/repos/${repoId}/placement`, label: "Placement Mode", icon: Briefcase, end: false, pro: true },
    { to: `/repos/${repoId}/audit`, label: "Codebase Audit", icon: ShieldCheck, end: false, pro: true },
    { to: `/repos/${repoId}/roadmap`, label: "Roadmap", icon: Map, end: false, pro: false },
    { to: `/repos/${repoId}/questions`, label: "Q&A Bank", icon: HelpCircle, end: false, pro: false },
  ];

  return (
    <div className="mt-4 flex gap-1.5 overflow-x-auto pb-1">
      {tabs.map((tab) => {
        const Icon = tab.icon;
        return (
          <NavLink
            key={tab.to}
            to={tab.to}
            end={tab.end}
            className={({ isActive }) =>
              `inline-flex shrink-0 items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-semibold transition ${
                isActive
                  ? "border-brand-600 bg-brand-600 text-white shadow-sm"
                  : "border-slate-200 bg-white text-slate-700 hover:border-brand-600/40 hover:bg-slate-50 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-300 dark:hover:bg-slate-800"
              }`
            }
          >
            <Icon className="h-3.5 w-3.5" />
            <span>{tab.label}</span>
            {tab.pro && !isPro && (
              <Lock className="h-3 w-3 opacity-70" />
            )}
          </NavLink>
        );
      })}
    </div>
  );
}
