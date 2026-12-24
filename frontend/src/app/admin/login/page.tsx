"use client";

import React, { Suspense, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import {
  AlertCircle,
  ArrowLeft,
  CreditCard,
  Lock,
  Shield,
  ShieldAlert,
  ShieldCheck,
  Users,
} from "lucide-react";
import { AdminApiError, getAdminBackendBase, loginAdmin } from "@/lib/adminApi";

const TOKEN_STORAGE_KEY = "cipher_admin_bearer_token";
const REFRESH_STORAGE_KEY = "cipher_admin_refresh_token";

interface PortalOption {
  id: string;
  label: string;
  roleHint: string;
  expectedDomain?: string;
  restricted?: boolean;
  icon: React.ComponentType<{ className?: string }>;
}

const PORTAL_OPTIONS: PortalOption[] = [
  {
    id: "CYBERCRIME",
    label: "Cybercrime Administration",
    roleHint: "CYBERCRIME_ADMIN",
    expectedDomain: "CYBERCRIME",
    icon: Shield,
  },
  {
    id: "ONLINE_FRAUD",
    label: "Online Fraud Administration",
    roleHint: "ONLINE_FRAUD_ADMIN",
    expectedDomain: "ONLINE_FRAUD",
    icon: CreditCard,
  },
  {
    id: "WOMEN_SAFETY",
    label: "Women Safety Administration",
    roleHint: "WOMEN_SAFETY_ADMIN",
    expectedDomain: "WOMEN_SAFETY",
    restricted: true,
    icon: ShieldAlert,
  },
  {
    id: "CHILD_SAFETY",
    label: "Child Safety Administration",
    roleHint: "CHILD_SAFETY_ADMIN",
    expectedDomain: "CHILD_SAFETY",
    restricted: true,
    icon: Lock,
  },
  {
    id: "DISTRICT",
    label: "District Admin / Auditor",
    roleHint: "DISTRICT_ADMIN · AUDITOR",
    icon: Users,
  },
];

function AdminLoginForm() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const initialDomain = (searchParams.get("domain") || "").toUpperCase();

  const [selectedPortal, setSelectedPortal] = useState<string>(() =>
    PORTAL_OPTIONS.some((p) => p.id === initialDomain) ? initialDomain : "DISTRICT"
  );
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const activeOption =
    PORTAL_OPTIONS.find((p) => p.id === selectedPortal) ?? PORTAL_OPTIONS[4];

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const res = await loginAdmin({
        email: email.trim(),
        password,
        expected_domain: activeOption.expectedDomain,
      });
      window.sessionStorage.setItem(TOKEN_STORAGE_KEY, res.access_token);
      if (res.refresh_token) {
        window.sessionStorage.setItem(REFRESH_STORAGE_KEY, res.refresh_token);
      }
      router.push(res.redirect_path);
    } catch (err) {
      if (err instanceof AdminApiError) {
        setError(err.message);
      } else {
        setError(
          `Unable to reach CIPHER backend at ${getAdminBackendBase()}. Ensure the FastAPI server is running.`
        );
      }
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="flex min-h-screen flex-col bg-[#f6f6f9] text-[#141414]">
      <header className="border-b border-slate-200 bg-white px-6 py-3.5">
        <div className="mx-auto flex max-w-5xl items-center justify-between">
          <Link
            href="/"
            className="inline-flex items-center gap-2 text-xs font-medium text-slate-600 hover:text-slate-900"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            Back to CIPHER Portal Hub
          </Link>
          <span className="text-[11px] font-medium text-slate-500">
            Centralized Supabase Auth · RBAC / ABAC
          </span>
        </div>
      </header>

      <main className="mx-auto grid w-full max-w-5xl flex-1 items-center gap-8 px-6 py-10 lg:grid-cols-12">
        <section className="space-y-4 lg:col-span-7">
          <div className="flex items-center gap-2.5">
            <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-[#1b1a33] text-white">
              <ShieldCheck className="h-5 w-5" />
            </div>
            <div>
              <h1 className="text-xl font-semibold text-slate-900">
                CIPHER Administrator Sign-In
              </h1>
              <p className="text-xs text-slate-500">
                Select your authorized workspace and sign in with your verified operator account.
              </p>
            </div>
          </div>

          <div className="grid gap-2.5 sm:grid-cols-2">
            {PORTAL_OPTIONS.map((opt) => {
              const Icon = opt.icon;
              const active = opt.id === selectedPortal;
              return (
                <button
                  key={opt.id}
                  type="button"
                  aria-pressed={active}
                  onClick={() => {
                    setSelectedPortal(opt.id);
                    setError(null);
                  }}
                  className={`flex items-start gap-3 rounded-lg border p-3.5 text-left transition ${
                    active
                      ? "border-[#1b1a33] bg-white ring-2 ring-indigo-600/25"
                      : "border-slate-200 bg-white/80 hover:border-slate-300"
                  }`}
                >
                  <div
                    className={`mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-md ${
                      active
                        ? "bg-[#1b1a33] text-white"
                        : "bg-slate-100 text-slate-600"
                    }`}
                  >
                    <Icon className="h-4 w-4" />
                  </div>
                  <div className="min-w-0">
                    <p className="text-xs font-semibold text-slate-900">
                      {opt.label}
                    </p>
                    <p className="mt-0.5 font-mono text-[10px] text-slate-500">
                      {opt.roleHint}
                    </p>
                    {opt.restricted && (
                      <span className="mt-1 inline-block rounded border border-rose-200 bg-rose-50 px-1.5 py-0.5 text-[9px] font-semibold uppercase text-rose-700">
                        Restricted Clearance
                      </span>
                    )}
                  </div>
                </button>
              );
            })}
          </div>

          <p className="text-[11px] leading-relaxed text-slate-500">
            Selecting a workspace here never grants access to that domain. All roles,
            allowed domains, and sensitive-data clearances are verified exclusively by
            the backend from server-controlled Supabase{" "}
            <code className="rounded bg-slate-200/70 px-1 py-0.5">
              app_metadata
            </code>{" "}
            claims.
          </p>
        </section>

        <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm lg:col-span-5">
          <div className="mb-4 border-b border-slate-100 pb-3">
            <p className="text-[10px] font-semibold uppercase tracking-wider text-indigo-700">
              Signing in to
            </p>
            <h2 className="mt-0.5 text-sm font-semibold text-slate-900">
              {activeOption.label}
            </h2>
          </div>

          {error && (
            <div
              role="alert"
              className="mb-4 flex items-start gap-2 rounded-lg border border-rose-200 bg-rose-50 px-3 py-2.5 text-xs text-rose-800"
            >
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
              <span>{error}</span>
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label
                htmlFor="admin-email"
                className="block text-xs font-medium text-slate-700"
              >
                Verified Operator Email
              </label>
              <input
                id="admin-email"
                type="email"
                required
                autoComplete="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="operator@domain.gov.in"
                className="mt-1 w-full rounded-md border border-slate-300 px-3 py-2 text-xs text-slate-900 focus:border-indigo-600 focus:outline-none"
              />
            </div>

            <div>
              <label
                htmlFor="admin-password"
                className="block text-xs font-medium text-slate-700"
              >
                Password
              </label>
              <input
                id="admin-password"
                type="password"
                required
                autoComplete="current-password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="••••••••••••"
                className="mt-1 w-full rounded-md border border-slate-300 px-3 py-2 text-xs text-slate-900 focus:border-indigo-600 focus:outline-none"
              />
            </div>

            <button
              type="submit"
              disabled={loading}
              className="w-full rounded-md bg-[#1b1a33] px-4 py-2.5 text-xs font-semibold text-white transition hover:bg-indigo-900 disabled:opacity-60"
            >
              {loading ? "Verifying credentials..." : "Sign In to Authorized Workspace"}
            </button>
          </form>

          <div className="mt-5 flex items-center justify-between border-t border-slate-100 pt-3 text-[11px] text-slate-500">
            <Link href="/citizen/intake" className="text-indigo-700 hover:underline">
              Citizen Intake Portal
            </Link>
            <span>No mock accounts enabled</span>
          </div>
        </section>
      </main>
    </div>
  );
}

export default function AdminLoginPage() {
  return (
    <Suspense
      fallback={
        <div className="flex min-h-screen items-center justify-center bg-[#f6f6f9] text-xs text-slate-500">
          Loading administrator sign-in...
        </div>
      }
    >
      <AdminLoginForm />
    </Suspense>
  );
}
