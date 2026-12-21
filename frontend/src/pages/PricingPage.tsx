import { AlertCircle, Check, Loader2, ShieldAlert, Sparkles } from "lucide-react";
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

export function PricingPage() {
  const { user, refreshMe } = useAuth();
  const navigate = useNavigate();

  const [billing, setBilling] = useState<BillingMeResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [subscribing, setSubscribing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [mockCheckoutSub, setMockCheckoutSub] = useState<SubscribeResponse | null>(null);
  const [confirmingMock, setConfirmingMock] = useState(false);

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

  const handleUpgrade = async () => {
    setError(null);
    if (!user) {
      navigate("/auth?mode=signup&next=/pricing");
      return;
    }
    setSubscribing(true);
    try {
      const sub = await apiFetch<SubscribeResponse>("/billing/subscribe", { method: "POST" });
      if (sub.already_active) {
        await loadBilling();
        await refreshMe();
        return;
      }

      if (sub.mode === "mock") {
        setMockCheckoutSub(sub);
        return;
      }

      const loaded = await loadRazorpayScript();
      if (!loaded || !window.Razorpay || !sub.razorpay_key_id || (!sub.razorpay_order_id && !sub.razorpay_subscription_id)) {
        throw new Error("Could not initialize Razorpay Checkout.");
      }

      const checkoutOptions: Record<string, unknown> = {
        key: sub.razorpay_key_id,
        name: "RepoLearn Pro",
        description: "₹99/month — 20 repos/month & unlimited sandbox runs",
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
            preferences: {
              show_default_blocks: true,
            },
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
      setSubscribing(false);
    }
  };

  const handleConfirmMock = async () => {
    if (!mockCheckoutSub) return;
    setConfirmingMock(true);
    setError(null);
    try {
      const updated = await apiFetch<BillingMeResponse>("/billing/mock-confirm", {
        method: "POST",
        body: JSON.stringify({ subscription_id: mockCheckoutSub.subscription_id }),
      });
      setBilling(updated);
      setMockCheckoutSub(null);
      await refreshMe();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not complete demo checkout.");
    } finally {
      setConfirmingMock(false);
    }
  };

  const isPro = billing?.plan === "pro";

  return (
    <div className="mx-auto max-w-5xl px-4 py-12 sm:px-6">
      <div className="text-center">
        <h1 className="text-3xl font-bold text-slate-900 dark:text-white">Simple Student Pricing</h1>
        <p className="mt-2 text-sm text-slate-600 dark:text-slate-400">
          Start free with 2 repositories a month, or upgrade to Pro for deeper daily practice.
        </p>
      </div>

      {error && (
        <div className="mx-auto mt-6 flex max-w-2xl items-center gap-2 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700 dark:border-red-900/60 dark:bg-red-950/40 dark:text-red-300">
          <AlertCircle className="h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {user && !loading && billing && (
        <div className="mx-auto mt-6 max-w-2xl rounded-xl border border-slate-200 bg-white p-4 text-sm shadow-sm dark:border-slate-800 dark:bg-slate-900">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <span className="text-slate-500 dark:text-slate-400">Current plan: </span>
              <span className="font-bold uppercase text-brand-600 dark:text-indigo-400">{billing.plan}</span>
            </div>
            <div className="text-xs text-slate-500 dark:text-slate-400">
              Repos this month: {billing.usage.repos_this_month} / {billing.usage.repos_limit} · Sandbox runs today:{" "}
              {billing.usage.sandbox_runs_today}
              {billing.usage.sandbox_runs_limit !== null ? ` / ${billing.usage.sandbox_runs_limit}` : " (Unlimited)"}
            </div>
          </div>
        </div>
      )}

      <div className="mt-10 grid gap-6 md:grid-cols-2">
        {/* Free Tier */}
        <div className="flex flex-col justify-between rounded-2xl border border-slate-200 bg-white p-7 shadow-sm dark:border-slate-800 dark:bg-slate-900">
          <div>
            <h2 className="text-lg font-bold text-slate-900 dark:text-white">Free</h2>
            <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">For trying out repositories</p>
            <div className="mt-5 flex items-baseline gap-1">
              <span className="text-4xl font-extrabold text-slate-900 dark:text-white">₹0</span>
              <span className="text-sm text-slate-500 dark:text-slate-400">/month</span>
            </div>

            <ul className="mt-6 space-y-3 text-sm text-slate-700 dark:text-slate-300">
              <li className="flex items-center gap-2">
                <Check className="h-4 w-4 text-brand-600" />2 analyzed repositories per month
              </li>
              <li className="flex items-center gap-2">
                <Check className="h-4 w-4 text-brand-600" />
                20 sandbox test runs per day
              </li>
              <li className="flex items-center gap-2">
                <Check className="h-4 w-4 text-brand-600" />
                Validated interview Q&amp;A &amp; 3-level hints
              </li>
            </ul>
          </div>

          <div className="mt-8">
            <span className="block w-full rounded-lg border border-slate-200 py-2.5 text-center text-sm font-semibold text-slate-600 dark:border-slate-700 dark:text-slate-300">
              {user && !isPro ? "Your current plan" : "Included by default"}
            </span>
          </div>
        </div>

        {/* Pro Tier */}
        <div className="flex flex-col justify-between rounded-2xl border-2 border-brand-600 bg-white p-7 shadow-md dark:bg-slate-900">
          <div>
            <div className="flex items-center justify-between">
              <h2 className="text-lg font-bold text-slate-900 dark:text-white">Pro</h2>
              <span className="inline-flex items-center gap-1 rounded-full bg-brand-50 px-2.5 py-0.5 text-xs font-semibold text-brand-700 dark:bg-brand-600/20 dark:text-indigo-300">
                <Sparkles className="h-3 w-3" />
                Popular
              </span>
            </div>
            <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">For interview prep &amp; deep dives</p>
            <div className="mt-5 flex items-baseline gap-1">
              <span className="text-4xl font-extrabold text-slate-900 dark:text-white">₹99</span>
              <span className="text-sm text-slate-500 dark:text-slate-400">/month</span>
            </div>

            <ul className="mt-6 space-y-3 text-sm text-slate-700 dark:text-slate-300">
              <li className="flex items-center gap-2">
                <Check className="h-4 w-4 text-brand-600" />
                20 analyzed repositories per month
              </li>
              <li className="flex items-center gap-2">
                <Check className="h-4 w-4 text-brand-600" />
                Unlimited daily sandbox test runs
              </li>
              <li className="flex items-center gap-2">
                <Check className="h-4 w-4 text-brand-600" />
                Priority Claude analysis &amp; verification
              </li>
            </ul>
          </div>

          <div className="mt-8">
            {isPro ? (
              <span className="block w-full rounded-lg bg-emerald-600 py-2.5 text-center text-sm font-semibold text-white">
                Pro Plan Active
              </span>
            ) : (
              <button
                type="button"
                disabled={subscribing}
                onClick={() => void handleUpgrade()}
                className="inline-flex w-full items-center justify-center gap-2 rounded-lg bg-brand-600 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-brand-700 disabled:opacity-60"
              >
                {subscribing ? <Loader2 className="h-4 w-4 animate-spin" /> : null}
                Upgrade to Pro — ₹99/mo
              </button>
            )}
          </div>
        </div>
      </div>

      {/* Clearly-labelled Mock Checkout Modal when Razorpay keys are missing */}
      {mockCheckoutSub && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/60 p-4">
          <div className="w-full max-w-md rounded-2xl border border-slate-200 bg-white p-6 shadow-xl dark:border-slate-800 dark:bg-slate-900">
            <div className="flex items-center gap-2 text-amber-600 dark:text-amber-400">
              <ShieldAlert className="h-5 w-5" />
              <span className="text-xs font-bold uppercase tracking-wider">Mock Checkout (Demo Mode)</span>
            </div>
            <h3 className="mt-2 text-lg font-bold text-slate-900 dark:text-white">
              Complete RepoLearn Pro Demo Payment
            </h3>
            <p className="mt-2 text-sm text-slate-600 dark:text-slate-300">
              Razorpay test/live keys are not set in <code className="font-mono text-xs">.env</code>, so this
              clearly-labelled mock checkout simulates the Razorpay subscription approval flow.
            </p>
            <div className="mt-4 rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs text-slate-700 dark:border-slate-800 dark:bg-slate-950 dark:text-slate-300">
              <p>Plan: RepoLearn Pro (₹99/month)</p>
              <p className="mt-1 font-mono">Subscription ID: {mockCheckoutSub.subscription_id}</p>
            </div>
            <div className="mt-5 flex justify-end gap-2.5">
              <button
                type="button"
                onClick={() => setMockCheckoutSub(null)}
                className="rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium text-slate-700 dark:border-slate-700 dark:text-slate-300"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={confirmingMock}
                onClick={() => void handleConfirmMock()}
                className="inline-flex items-center gap-1.5 rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-700 disabled:opacity-60"
              >
                {confirmingMock ? <Loader2 className="h-4 w-4 animate-spin" /> : null}
                Simulate Successful Payment
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
