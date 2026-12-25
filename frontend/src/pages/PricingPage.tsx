import {
  AlertCircle,
  Check,
  CreditCard,
  Loader2,
  Minus,
  ShieldAlert,
  Sparkles,
} from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { ApiError, apiFetch } from "../lib/api";
import type { BillingMeResponse, SubscribeResponse } from "../types/api";

declare global {
  interface Window {
    Razorpay?: new (options: Record<string, unknown>) => { open: () => void };
  }
}

function loadRazorpayScript(): Promise<boolean> {
  return new Promise((resolve) => {
    if (window.Razorpay) {
      resolve(true);
      return;
    }
    const script = document.createElement("script");
    script.src = "https://checkout.razorpay.com/v1/checkout.js";
    script.onload = () => resolve(true);
    script.onerror = () => resolve(false);
    document.body.appendChild(script);
  });
}

const COMPARISON_ROWS: { feature: string; free: string | boolean; pro: string | boolean }[] = [
  { feature: "Repository analyses / month", free: "2 / month", pro: "30 / month" },
  { feature: "Basic project summary & feature detection", free: true, pro: true },
  { feature: "Code-grounded interview questions", free: "5 per project", pro: "Unlimited" },
  { feature: "Architecture preview", free: "Basic flow", pro: "Full Interactive Map" },
  { feature: "API routes, DB schema & dependency explorer", free: false, pro: true },
  { feature: "AI Mock Interviewer (follow-ups & rubric)", free: false, pro: true },
  { feature: "Project-to-Placement Mode (resume + pitches)", free: false, pro: true },
  { feature: "AI Debugging Mentor", free: "3 runs / day", pro: "Unlimited + deep analysis" },
  { feature: "Sandbox rebuild test runs", free: "20 runs / day", pro: "Unlimited" },
  { feature: "Full Codebase Audit (security, perf, debt)", free: false, pro: true },
  { feature: "PDF Audit Report export", free: false, pro: true },
  { feature: "Personalized Learning Roadmap", free: "Day 1 preview", pro: "Full plan + tracking" },
  { feature: "Developer Analytics & weak-area insights", free: "Basic counts", pro: "Full trends & mastery" },
];

function UsageBar({ label, used, limit }: { label: string; used: number; limit: number | null }) {
  const pct = limit ? Math.min(100, Math.round((used / limit) * 100)) : 100;
  return (
    <div>
      <div className="flex items-center justify-between text-xs font-medium">
        <span className="text-slate-600 dark:text-slate-400">{label}</span>
        <span className="font-semibold text-slate-900 dark:text-white">
          {used} {limit !== null ? `/ ${limit}` : "(Unlimited)"}
        </span>
      </div>
      <div className="mt-1.5 h-2 overflow-hidden rounded-full bg-slate-100 dark:bg-slate-800">
        <div
          className={`h-full rounded-full transition-all ${
            limit !== null && pct >= 90 ? "bg-rose-500" : limit === null ? "bg-emerald-500" : "bg-brand-600"
          }`}
          style={{ width: `${limit === null ? 24 : Math.max(4, pct)}%` }}
        />
      </div>
    </div>
  );
}

export function PricingPage() {
  const { user, refreshMe } = useAuth();
  const navigate = useNavigate();

  const [billing, setBilling] = useState<BillingMeResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [interval, setInterval] = useState<"monthly" | "yearly">("yearly");
  const [subscribing, setSubscribing] = useState<"monthly" | "yearly" | null>(null);
  const [canceling, setCanceling] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [infoNotice, setInfoNotice] = useState<string | null>(null);
  const [localSandboxSub, setLocalSandboxSub] = useState<SubscribeResponse | null>(null);
  const [confirmingLocal, setConfirmingLocal] = useState(false);

  const loadBilling = useCallback(async () => {
    if (!user) {
      setLoading(false);
      return;
    }
    try {
      const res = await apiFetch<BillingMeResponse>("/billing/me");
      setBilling(res);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not load billing status.");
    } finally {
      setLoading(false);
    }
  }, [user]);

  useEffect(() => {
    void loadBilling();
  }, [loadBilling]);

  const handleUpgrade = async (selectedInterval: "monthly" | "yearly") => {
    setError(null);
    setInfoNotice(null);
    if (!user) {
      navigate("/auth?mode=signup&next=/pricing");
      return;
    }
    setSubscribing(selectedInterval);
    try {
      const sub = await apiFetch<SubscribeResponse>("/billing/subscribe", {
        method: "POST",
        body: JSON.stringify({ billing_interval: selectedInterval, checkout_type: "order" }),
      });
      if (sub.already_active) {
        await loadBilling();
        await refreshMe();
        setInfoNotice("Your Pro subscription is already active.");
        return;
      }

      if (sub.mode === "mock") {
        setLocalSandboxSub(sub);
        return;
      }

      const loaded = await loadRazorpayScript();
      if (!loaded || !window.Razorpay || !sub.razorpay_key_id || (!sub.razorpay_order_id && !sub.razorpay_subscription_id)) {
        throw new Error("Could not initialize Razorpay Checkout.");
      }

      const amountLabel = selectedInterval === "yearly" ? "₹999/year" : "₹149/month";
      const checkoutOptions: Record<string, unknown> = {
        key: sub.razorpay_key_id,
        name: "RepoLearn Pro",
        description: `${amountLabel} — 30 repos/mo, AI Mock Interviews, Audits & Placement Mode`,
        prefill: { email: user.email, name: user.display_name },
        theme: { color: "#4f46e5" },
        config: {
          display: {
            blocks: {
              upi_block: {
                name: "Pay via UPI (QR / GPay / PhonePe / Paytm)",
                instruments: [{ method: "upi" }],
              },
            },
            sequence: ["block.upi_block"],
            preferences: { show_default_blocks: true },
          },
        },
        handler: async (response: {
          razorpay_payment_id: string;
          razorpay_order_id?: string;
          razorpay_subscription_id?: string;
          razorpay_signature: string;
        }) => {
          try {
            const verified = await apiFetch<BillingMeResponse>("/billing/verify", {
              method: "POST",
              body: JSON.stringify(response),
            });
            setBilling(verified);
            setInfoNotice("Payment verified and RepoLearn Pro is now active!");
            await refreshMe();
          } catch (err) {
            setError(err instanceof ApiError ? err.message : "Payment verification failed.");
          }
        },
      };

      if (sub.razorpay_order_id) {
        checkoutOptions.order_id = sub.razorpay_order_id;
        checkoutOptions.amount = sub.amount_paise;
        checkoutOptions.currency = sub.currency;
      } else if (sub.razorpay_subscription_id) {
        checkoutOptions.subscription_id = sub.razorpay_subscription_id;
      }

      const rzp = new window.Razorpay(checkoutOptions);
      rzp.open();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : err instanceof Error ? err.message : "Checkout failed.");
    } finally {
      setSubscribing(null);
    }
  };

  const handleConfirmLocalSandbox = async () => {
    if (!localSandboxSub) return;
    setConfirmingLocal(true);
    setError(null);
    try {
      const updated = await apiFetch<BillingMeResponse>("/billing/mock-confirm", {
        method: "POST",
        body: JSON.stringify({ subscription_id: localSandboxSub.subscription_id }),
      });
      setBilling(updated);
      setLocalSandboxSub(null);
      await refreshMe();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Local sandbox confirmation failed.");
    } finally {
      setConfirmingLocal(false);
    }
  };

  const handleCancel = async () => {
    if (!window.confirm("Cancel your active RepoLearn Pro plan? You will return to the Free tier immediately.")) {
      return;
    }
    setCanceling(true);
    setError(null);
    try {
      const updated = await apiFetch<BillingMeResponse>("/billing/cancel", { method: "POST" });
      setBilling(updated);
      setInfoNotice("Subscription cancelled. You are now on the Free plan.");
      await refreshMe();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not cancel subscription.");
    } finally {
      setCanceling(false);
    }
  };

  const isPro = billing?.plan === "pro";

  return (
    <div className="mx-auto max-w-6xl px-4 py-12 sm:px-6 animate-fade-in">
      <div className="mx-auto max-w-2xl text-center">
        <span className="inline-flex items-center gap-1.5 rounded-full border border-indigo-200 bg-brand-50 px-3 py-1 text-xs font-semibold text-brand-700 dark:border-indigo-900 dark:bg-brand-600/20 dark:text-indigo-300">
          <Sparkles className="h-3.5 w-3.5" />
          Placement-Ready Developer Pricing
        </span>
        <h1 className="mt-4 text-3xl font-extrabold tracking-tight text-slate-900 dark:text-white sm:text-4xl">
          Start free. Upgrade when preparing for real interviews.
        </h1>
        <p className="mt-2.5 text-sm text-slate-600 dark:text-slate-400">
          Free gives you genuine value on real repos. Pro unlocks deep audits, interactive architecture maps, AI mock interviews, and Project-to-Placement Mode.
        </p>

        {/* Billing Toggle */}
        <div className="mt-6 inline-flex items-center rounded-xl border border-slate-200 bg-white p-1 shadow-sm dark:border-slate-800 dark:bg-slate-900">
          <button
            type="button"
            onClick={() => setInterval("monthly")}
            className={`rounded-lg px-4 py-1.5 text-xs font-semibold transition ${
              interval === "monthly" ? "bg-slate-900 text-white dark:bg-white dark:text-slate-900" : "text-slate-600 dark:text-slate-300"
            }`}
          >
            Monthly (₹149/mo)
          </button>
          <button
            type="button"
            onClick={() => setInterval("yearly")}
            className={`inline-flex items-center gap-1.5 rounded-lg px-4 py-1.5 text-xs font-semibold transition ${
              interval === "yearly" ? "bg-brand-600 text-white" : "text-slate-600 dark:text-slate-300"
            }`}
          >
            Yearly (₹999/yr)
            <span className="rounded-full bg-white/20 px-1.5 py-0.5 text-[10px]">SAVE 44%</span>
          </button>
        </div>
      </div>

      {error && (
        <div className="mx-auto mt-6 flex max-w-3xl items-start gap-2 rounded-xl border border-red-200 bg-red-50 p-3.5 text-sm text-red-700 dark:border-red-900/60 dark:bg-red-950/40 dark:text-red-300">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {infoNotice && (
        <div className="mx-auto mt-6 flex max-w-3xl items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 p-3.5 text-sm text-emerald-800 dark:border-emerald-900/60 dark:bg-emerald-950/40 dark:text-emerald-200">
          <Check className="h-4 w-4 shrink-0" />
          <span>{infoNotice}</span>
        </div>
      )}

      {/* Payment Gateway Notice when Razorpay isn't configured */}
      {!loading && billing && !billing.payments_enabled && !billing.mock_billing_enabled && (
        <div className="mx-auto mt-6 flex max-w-3xl items-start gap-2.5 rounded-xl border border-amber-200 bg-amber-50 p-4 text-xs text-amber-900 dark:border-amber-900/60 dark:bg-amber-950/30 dark:text-amber-200">
          <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
          <div>
            <p className="font-bold">Live payment checkout is currently awaiting Razorpay configuration</p>
            <p className="mt-0.5">
              For security, simulated payment upgrades are disabled in production. Configure <code className="font-mono">RAZORPAY_KEY_ID</code> and <code className="font-mono">RAZORPAY_KEY_SECRET</code> on the backend to accept real ₹149/month and ₹999/year payments.
            </p>
          </div>
        </div>
      )}

      {/* Subscription & Usage Dashboard */}
      {user && !loading && billing && (
        <div className="mx-auto mt-8 max-w-4xl rounded-2xl border border-slate-200 bg-white p-6 shadow-sm dark:border-slate-800 dark:bg-slate-900">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 pb-4 dark:border-slate-800">
            <div className="flex items-center gap-2.5">
              <CreditCard className="h-5 w-5 text-brand-600" />
              <div>
                <p className="text-sm font-bold text-slate-900 dark:text-white">Subscription &amp; Usage Dashboard</p>
                <p className="text-xs text-slate-500">
                  Plan: <span className="font-bold uppercase text-brand-600 dark:text-indigo-400">{billing.plan}</span>
                  {isPro ? ` (${billing.billing_interval})` : ""} · Status: <span className="capitalize">{billing.subscription_status}</span>
                  {billing.current_end ? ` · Valid until ${new Date(billing.current_end).toLocaleDateString()}` : ""}
                </p>
              </div>
            </div>
            {isPro && (
              <button
                type="button"
                disabled={canceling}
                onClick={() => void handleCancel()}
                className="rounded-lg border border-red-200 px-3 py-1.5 text-xs font-semibold text-red-600 hover:bg-red-50 dark:border-red-900/60 dark:text-red-400 dark:hover:bg-red-950/30"
              >
                {canceling ? "Cancelling..." : "Cancel Plan"}
              </button>
            )}
          </div>

          <div className="mt-4 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <UsageBar label="Monthly Repos" used={billing.usage.repos_this_month} limit={billing.usage.repos_limit} />
            <UsageBar label="Debug Runs Today" used={billing.usage.debug_runs_today ?? 0} limit={billing.usage.debug_runs_limit ?? null} />
            <UsageBar label="Sandbox Runs Today" used={billing.usage.sandbox_runs_today} limit={billing.usage.sandbox_runs_limit} />
            <UsageBar label="Mock Interviews Done" used={billing.usage.mock_interviews_completed ?? 0} limit={isPro ? null : 0} />
          </div>
        </div>
      )}

      {/* 3 Plan Cards */}
      <div className="mt-10 grid gap-6 lg:grid-cols-3">
        {/* Free */}
        <div className="flex flex-col justify-between rounded-2xl border border-slate-200 bg-white p-7 shadow-sm dark:border-slate-800 dark:bg-slate-900">
          <div>
            <h2 className="text-lg font-bold text-slate-900 dark:text-white">Free</h2>
            <p className="mt-1 text-xs text-slate-500">Explore real repositories risk-free</p>
            <div className="mt-5 flex items-baseline gap-1">
              <span className="text-4xl font-extrabold text-slate-900 dark:text-white">₹0</span>
              <span className="text-sm text-slate-500">/month</span>
            </div>
            <ul className="mt-6 space-y-2.5 text-sm text-slate-700 dark:text-slate-300">
              {[
                "2 repository analyses / month",
                "Basic summaries & feature detection",
                "5 interview questions per project",
                "Basic architecture flow preview",
                "3 AI debugging analyses / day",
                "20 sandbox runs / day & Day 1 roadmap",
              ].map((item) => (
                <li key={item} className="flex items-start gap-2">
                  <Check className="mt-0.5 h-4 w-4 shrink-0 text-slate-400" />
                  <span>{item}</span>
                </li>
              ))}
            </ul>
          </div>
          <div className="mt-8">
            <span className="block w-full rounded-lg border border-slate-200 py-2.5 text-center text-sm font-semibold text-slate-600 dark:border-slate-700 dark:text-slate-300">
              {user && !isPro ? "Current Plan" : "Included Free"}
            </span>
          </div>
        </div>

        {/* Pro Monthly */}
        <div className={`flex flex-col justify-between rounded-2xl bg-white p-7 shadow-sm dark:bg-slate-900 ${
          interval === "monthly" ? "border-2 border-brand-600 shadow-md" : "border border-slate-200 dark:border-slate-800"
        }`}>
          <div>
            <div className="flex items-center justify-between">
              <h2 className="text-lg font-bold text-slate-900 dark:text-white">Pro Monthly</h2>
              <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-[11px] font-semibold text-slate-600 dark:bg-slate-800 dark:text-slate-300">
                Flexible
              </span>
            </div>
            <p className="mt-1 text-xs text-slate-500">Full AI prep billed month-to-month</p>
            <div className="mt-5 flex items-baseline gap-1">
              <span className="text-4xl font-extrabold text-slate-900 dark:text-white">₹149</span>
              <span className="text-sm text-slate-500">/month</span>
            </div>
            <ul className="mt-6 space-y-2.5 text-sm text-slate-700 dark:text-slate-300">
              {[
                "30 deep repository analyses / month",
                "Interactive Architecture Map + route/DB explorer",
                "AI Mock Interviewer with follow-ups & grading",
                "Project-to-Placement Mode (resume + pitches)",
                "Full Codebase Audit & PDF report exports",
                "Unlimited debugging, roadmaps & analytics",
              ].map((item) => (
                <li key={item} className="flex items-start gap-2">
                  <Check className="mt-0.5 h-4 w-4 shrink-0 text-brand-600" />
                  <span>{item}</span>
                </li>
              ))}
            </ul>
          </div>
          <div className="mt-8">
            {isPro && billing?.billing_interval === "monthly" ? (
              <span className="block w-full rounded-lg bg-emerald-600 py-2.5 text-center text-sm font-semibold text-white">
                Active Plan
              </span>
            ) : (
              <button
                type="button"
                disabled={subscribing !== null || isPro}
                onClick={() => void handleUpgrade("monthly")}
                className="inline-flex w-full items-center justify-center gap-2 rounded-lg border border-brand-600 bg-white py-2.5 text-sm font-semibold text-brand-600 transition hover:bg-brand-50 disabled:opacity-60 dark:bg-slate-950 dark:text-indigo-400 dark:hover:bg-brand-600/10"
              >
                {subscribing === "monthly" ? <Loader2 className="h-4 w-4 animate-spin" /> : null}
                Choose Monthly — ₹149/mo
              </button>
            )}
          </div>
        </div>

        {/* Pro Yearly */}
        <div className={`flex flex-col justify-between rounded-2xl bg-white p-7 shadow-md dark:bg-slate-900 ${
          interval === "yearly" ? "border-2 border-brand-600 ring-2 ring-brand-600/15" : "border-2 border-indigo-300 dark:border-indigo-900"
        }`}>
          <div>
            <div className="flex items-center justify-between">
              <h2 className="text-lg font-bold text-slate-900 dark:text-white">Pro Yearly</h2>
              <span className="inline-flex items-center gap-1 rounded-full bg-brand-600 px-2.5 py-0.5 text-[11px] font-bold text-white">
                <Sparkles className="h-3 w-3" />
                Save 44%
              </span>
            </div>
            <p className="mt-1 text-xs text-slate-500">Best value for placements (~₹83/month)</p>
            <div className="mt-5 flex items-baseline gap-1.5">
              <span className="text-4xl font-extrabold text-slate-900 dark:text-white">₹999</span>
              <span className="text-sm text-slate-500">/year</span>
              <span className="text-xs text-slate-400 line-through">₹1,788</span>
            </div>
            <ul className="mt-6 space-y-2.5 text-sm text-slate-700 dark:text-slate-300">
              {[
                "Everything in Pro Monthly for 12 months",
                "30 deep repository analyses every month",
                "Unlimited AI Mock Interviews & follow-ups",
                "Full Project-to-Placement career kit",
                "Unlimited Codebase Audits & PDF downloads",
                "Full Developer Analytics & weak-area coaching",
              ].map((item) => (
                <li key={item} className="flex items-start gap-2">
                  <Check className="mt-0.5 h-4 w-4 shrink-0 text-brand-600" />
                  <span>{item}</span>
                </li>
              ))}
            </ul>
          </div>
          <div className="mt-8">
            {isPro && billing?.billing_interval === "yearly" ? (
              <span className="block w-full rounded-lg bg-emerald-600 py-2.5 text-center text-sm font-semibold text-white">
                Active Plan
              </span>
            ) : (
              <button
                type="button"
                disabled={subscribing !== null || isPro}
                onClick={() => void handleUpgrade("yearly")}
                className="inline-flex w-full items-center justify-center gap-2 rounded-lg bg-brand-600 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-brand-700 disabled:opacity-60"
              >
                {subscribing === "yearly" ? <Loader2 className="h-4 w-4 animate-spin" /> : null}
                Upgrade Yearly — ₹999/yr
              </button>
            )}
          </div>
        </div>
      </div>

      {/* Feature Comparison Matrix */}
      <div className="mt-14 overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm dark:border-slate-800 dark:bg-slate-900">
        <div className="border-b border-slate-200 px-6 py-4 dark:border-slate-800">
          <h2 className="text-lg font-bold text-slate-900 dark:text-white">Full Feature Comparison</h2>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-50 text-xs uppercase text-slate-500 dark:bg-slate-950 dark:text-slate-400">
              <tr>
                <th className="px-6 py-3">Capability</th>
                <th className="px-6 py-3">Free (₹0/mo)</th>
                <th className="px-6 py-3 text-brand-700 dark:text-indigo-300">Pro (₹149/mo · ₹999/yr)</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {COMPARISON_ROWS.map((row) => (
                <tr key={row.feature}>
                  <td className="px-6 py-3 font-medium text-slate-800 dark:text-slate-200">{row.feature}</td>
                  <td className="px-6 py-3 text-slate-600 dark:text-slate-400">
                    {row.free === true ? <Check className="h-4 w-4 text-emerald-500" /> : row.free === false ? <Minus className="h-4 w-4 text-slate-300 dark:text-slate-700" /> : row.free}
                  </td>
                  <td className="px-6 py-3 font-semibold text-slate-900 dark:text-white">
                    {row.pro === true ? <Check className="h-4 w-4 text-brand-600" /> : row.pro}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Explicit local-dev-only sandbox checkout modal (never shown in production/Vercel) */}
      {localSandboxSub && billing?.mock_billing_enabled && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/60 p-4">
          <div className="w-full max-w-md rounded-2xl border border-amber-300 bg-white p-6 shadow-xl dark:border-amber-800 dark:bg-slate-900">
            <div className="flex items-center gap-2 text-amber-600 dark:text-amber-400">
              <ShieldAlert className="h-5 w-5" />
              <span className="text-xs font-bold uppercase tracking-wider">Local Developer Sandbox Only</span>
            </div>
            <h3 className="mt-2 text-lg font-bold text-slate-900 dark:text-white">Confirm Test Subscription</h3>
            <p className="mt-2 text-xs text-slate-600 dark:text-slate-300">
              <code className="font-mono">ALLOW_MOCK_BILLING=true</code> is active in non-production development mode. This never runs in production and does not process real money.
            </p>
            <div className="mt-4 rounded-lg bg-slate-50 p-3 font-mono text-xs dark:bg-slate-950">
              Interval: {localSandboxSub.billing_interval} · Amount: ₹{localSandboxSub.amount_paise / 100}
            </div>
            <div className="mt-5 flex justify-end gap-2">
              <button type="button" onClick={() => setLocalSandboxSub(null)} className="rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium text-slate-700 dark:border-slate-700 dark:text-slate-300">
                Cancel
              </button>
              <button
                type="button"
                disabled={confirmingLocal}
                onClick={() => void handleConfirmLocalSandbox()}
                className="rounded-lg bg-amber-600 px-4 py-2 text-sm font-semibold text-white hover:bg-amber-700 disabled:opacity-60"
              >
                {confirmingLocal ? "Activating..." : "Activate Test Plan"}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
