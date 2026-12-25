import {
  BarChart3,
  Bug,
  Code2,
  CreditCard,
  LayoutDashboard,
  LogOut,
  Menu,
  Moon,
  Sun,
  X,
} from "lucide-react";
import { useState } from "react";
import { Link, NavLink, useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { useTheme } from "../context/ThemeContext";

export function Navbar() {
  const { user, usage, logout } = useAuth();
  const { theme, toggleTheme } = useTheme();
  const navigate = useNavigate();
  const [mobileOpen, setMobileOpen] = useState(false);

  const handleLogout = () => {
    logout();
    setMobileOpen(false);
    navigate("/");
  };

  const navLinkClass = ({ isActive }: { isActive: boolean }) =>
    `inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-sm font-medium transition ${
      isActive
        ? "bg-brand-50 text-brand-700 dark:bg-brand-600/20 dark:text-indigo-300"
        : "text-slate-600 hover:bg-slate-100 hover:text-slate-900 dark:text-slate-300 dark:hover:bg-slate-900 dark:hover:text-white"
    }`;

  return (
    <header className="sticky top-0 z-30 border-b border-slate-200 bg-white/90 backdrop-blur dark:border-slate-800 dark:bg-slate-950/90">
      <div className="mx-auto flex h-14 max-w-6xl items-center justify-between px-4 sm:px-6">
        <div className="flex items-center gap-5">
          <Link to="/" className="flex items-center gap-2 font-semibold tracking-tight text-slate-900 dark:text-white">
            <span className="flex h-7 w-7 items-center justify-center rounded-md bg-brand-600 text-white shadow-sm">
              <Code2 className="h-4 w-4" />
            </span>
            <span>RepoLearn</span>
          </Link>

          <nav className="hidden items-center gap-1 md:flex">
            {user && (
              <>
                <NavLink to="/dashboard" className={navLinkClass}>
                  <LayoutDashboard className="h-4 w-4" />
                  Dashboard
                </NavLink>
                <NavLink to="/debug" className={navLinkClass}>
                  <Bug className="h-4 w-4" />
                  Debug Mentor
                </NavLink>
                <NavLink to="/analytics" className={navLinkClass}>
                  <BarChart3 className="h-4 w-4" />
                  Analytics
                </NavLink>
              </>
            )}
            <NavLink to="/pricing" className={navLinkClass}>
              <CreditCard className="h-4 w-4" />
              Pricing
            </NavLink>
          </nav>
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={toggleTheme}
            aria-label="Toggle light or dark mode"
            className="inline-flex h-8 w-8 items-center justify-center rounded-md border border-slate-200 text-slate-600 transition hover:bg-slate-100 dark:border-slate-800 dark:text-slate-300 dark:hover:bg-slate-900"
          >
            {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
          </button>

          {user ? (
            <>
              <span className="hidden items-center gap-2 rounded-full border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs font-medium text-slate-700 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-300 lg:inline-flex">
                <span>{user.display_name}</span>
                <span
                  className={`rounded-full px-1.5 py-0.5 text-[10px] font-semibold uppercase ${
                    usage?.plan === "pro"
                      ? "bg-brand-600 text-white"
                      : "bg-slate-200 text-slate-700 dark:bg-slate-800 dark:text-slate-300"
                  }`}
                >
                  {usage?.plan ?? "free"}
                </span>
              </span>
              <button
                type="button"
                onClick={handleLogout}
                className="hidden items-center gap-1.5 rounded-md border border-slate-200 px-3 py-1.5 text-sm font-medium text-slate-700 transition hover:bg-slate-100 dark:border-slate-800 dark:text-slate-200 dark:hover:bg-slate-900 sm:inline-flex"
              >
                <LogOut className="h-3.5 w-3.5" />
                <span>Log out</span>
              </button>
            </>
          ) : (
            <div className="hidden items-center gap-2 sm:flex">
              <Link
                to="/auth"
                className="rounded-md px-3 py-1.5 text-sm font-medium text-slate-700 transition hover:bg-slate-100 dark:text-slate-200 dark:hover:bg-slate-900"
              >
                Log in
              </Link>
              <Link
                to="/auth?mode=signup"
                className="rounded-md bg-brand-600 px-3.5 py-1.5 text-sm font-medium text-white shadow-sm transition hover:bg-brand-700"
              >
                Sign up
              </Link>
            </div>
          )}

          <button
            type="button"
            onClick={() => setMobileOpen((v) => !v)}
            aria-label="Toggle navigation menu"
            className="inline-flex h-8 w-8 items-center justify-center rounded-md border border-slate-200 text-slate-600 md:hidden dark:border-slate-800 dark:text-slate-300"
          >
            {mobileOpen ? <X className="h-4 w-4" /> : <Menu className="h-4 w-4" />}
          </button>
        </div>
      </div>

      {mobileOpen && (
        <div className="border-t border-slate-200 bg-white px-4 py-3 md:hidden dark:border-slate-800 dark:bg-slate-950">
          <div className="flex flex-col gap-1">
            {user && (
              <>
                <NavLink to="/dashboard" onClick={() => setMobileOpen(false)} className={navLinkClass}>
                  <LayoutDashboard className="h-4 w-4" />
                  Dashboard
                </NavLink>
                <NavLink to="/debug" onClick={() => setMobileOpen(false)} className={navLinkClass}>
                  <Bug className="h-4 w-4" />
                  Debug Mentor
                </NavLink>
                <NavLink to="/analytics" onClick={() => setMobileOpen(false)} className={navLinkClass}>
                  <BarChart3 className="h-4 w-4" />
                  Analytics
                </NavLink>
              </>
            )}
            <NavLink to="/pricing" onClick={() => setMobileOpen(false)} className={navLinkClass}>
              <CreditCard className="h-4 w-4" />
              Pricing
            </NavLink>
            {user ? (
              <button
                type="button"
                onClick={handleLogout}
                className="mt-2 inline-flex items-center gap-1.5 rounded-md border border-slate-200 px-3 py-2 text-sm font-medium text-slate-700 dark:border-slate-800 dark:text-slate-200"
              >
                <LogOut className="h-4 w-4" />
                Log out
              </button>
            ) : (
              <div className="mt-2 flex gap-2">
                <Link to="/auth" onClick={() => setMobileOpen(false)} className="flex-1 rounded-md border border-slate-200 py-2 text-center text-sm font-medium text-slate-700 dark:border-slate-800 dark:text-slate-200">
                  Log in
                </Link>
                <Link to="/auth?mode=signup" onClick={() => setMobileOpen(false)} className="flex-1 rounded-md bg-brand-600 py-2 text-center text-sm font-semibold text-white">
                  Sign up
                </Link>
              </div>
            )}
          </div>
        </div>
      )}
    </header>
  );
}
