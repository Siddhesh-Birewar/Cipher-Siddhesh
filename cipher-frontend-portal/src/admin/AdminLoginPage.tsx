import React, { useState } from 'react';
import {
  AlertCircle,
  ArrowLeft,
  CreditCard,
  Lock,
  Shield,
  ShieldAlert,
  ShieldCheck,
  Users,
} from 'lucide-react';
import { CipherLogoMark } from '../components/BrandMark';
import { SiteArchitecturalCanvas } from '../components/SiteArchitecturalCanvas';
import { AdminApiError, loginAdmin } from './adminApi';
import type { AdminLoginResponse } from './adminTypes';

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
    id: 'CYBERCRIME',
    label: 'Cybercrime Administration',
    roleHint: 'CYBERCRIME_ADMIN',
    expectedDomain: 'CYBERCRIME',
    icon: Shield,
  },
  {
    id: 'ONLINE_FRAUD',
    label: 'Online Fraud Administration',
    roleHint: 'ONLINE_FRAUD_ADMIN',
    expectedDomain: 'ONLINE_FRAUD',
    icon: CreditCard,
  },
  {
    id: 'WOMEN_SAFETY',
    label: 'Women Safety Administration',
    roleHint: 'WOMEN_SAFETY_ADMIN',
    expectedDomain: 'WOMEN_SAFETY',
    restricted: true,
    icon: ShieldAlert,
  },
  {
    id: 'CHILD_SAFETY',
    label: 'Child Safety Administration',
    roleHint: 'CHILD_SAFETY_ADMIN',
    expectedDomain: 'CHILD_SAFETY',
    restricted: true,
    icon: Lock,
  },
  {
    id: 'DISTRICT',
    label: 'District Admin / Auditor',
    roleHint: 'DISTRICT_ADMIN · AUDITOR',
    icon: Users,
  },
  {
    id: 'HITL',
    label: 'HITL Administration',
    roleHint: 'HITL_ADMIN · HUMAN REVIEW',
    icon: ShieldCheck,
  },
];

export interface AdminLoginPageProps {
  initialDomain?: string;
  onAuthenticated: (res: AdminLoginResponse, selectedPortal: string) => void;
  onManualToken: (token: string) => void;
  onReturnToLanding: () => void;
  onOpenCitizenPortal: () => void;
}

export const AdminLoginPage: React.FC<AdminLoginPageProps> = ({
  initialDomain,
  onAuthenticated,
  onManualToken,
  onReturnToLanding,
  onOpenCitizenPortal,
}) => {
  const normInit = (initialDomain || '').toUpperCase();
  const [selectedPortal, setSelectedPortal] = useState<string>(() =>
    PORTAL_OPTIONS.some((p) => p.id === normInit) ? normInit : 'DISTRICT',
  );
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [tokenDraft, setTokenDraft] = useState('');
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
      onAuthenticated(res, selectedPortal);
    } catch (err) {
      if (err instanceof AdminApiError) {
        setError(err.message);
      } else {
        setError('Unable to reach CIPHER backend service.');
      }
    } finally {
      setLoading(false);
    }
  }

  function handleManualSubmit(e: React.FormEvent) {
    e.preventDefault();
    const cleaned = tokenDraft.trim();
    if (!cleaned) return;
    setTokenDraft('');
    onManualToken(cleaned);
  }

  return (
    <div className="relative min-h-screen overflow-x-clip text-[#17283E] flex flex-col">
      <SiteArchitecturalCanvas mode="welcome" />
      <header className="sticky top-0 z-30 bg-transparent border-0 shadow-none backdrop-blur-none">
        <div className="max-w-[1160px] mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between gap-3">
          <button
            type="button"
            onClick={onReturnToLanding}
            className="flex items-center gap-2.5 min-h-[44px] rounded-lg focus-visible:outline-2 focus-visible:outline-[#17283E]"
          >
            <CipherLogoMark size={34} />
            <span className="font-brand text-[17px] font-extrabold tracking-[0.14em] text-[#17283E]">
              CIPHER
            </span>
          </button>

          <div className="flex items-center gap-2 sm:gap-3">
            <button
              type="button"
              onClick={onOpenCitizenPortal}
              className="hidden sm:inline-flex items-center px-3 py-2 min-h-[40px] rounded-lg text-xs font-medium text-[#697586] hover:text-[#17283E] hover:bg-[#EAE6DE]/60 transition-colors"
            >
              Citizen Portal
            </button>
            <button
              type="button"
              onClick={onReturnToLanding}
              aria-label="Back to Home"
              className="inline-flex items-center gap-1.5 px-3 py-2 min-h-[40px] rounded-lg border border-[#E8E4DC] bg-white text-xs font-medium text-[#17283E] hover:bg-[#EAE6DE]/50 transition-colors"
            >
              <ArrowLeft className="w-3.5 h-3.5" aria-hidden="true" />
              <span className="hidden sm:inline">Back to Home</span>
            </button>
          </div>
        </div>
      </header>

      <main className="relative z-10 flex-1 w-full max-w-[1160px] mx-auto px-4 sm:px-6 lg:px-8 py-8 sm:py-12">
        <div className="mb-6 flex items-center gap-2 text-[11px] font-mono tracking-[0.16em] uppercase text-[#7D5D2E]">
          <ShieldCheck className="w-4 h-4" aria-hidden="true" />
          <span>Centralized Administrator Access · Supabase Auth RBAC / ABAC</span>
        </div>

        <div className="grid gap-8 items-start lg:grid-cols-12">
          <section className="space-y-5 lg:col-span-7">
            <div>
              <h1 className="font-brand text-2xl sm:text-3xl font-bold text-[#17283E]">
                Administrator Sign-In
              </h1>
              <p className="mt-1.5 text-sm text-[#697586]">
                Select your authorized domain workspace and authenticate with your
                verified CIPHER operator account. Fictional personas are disabled.
              </p>
            </div>

            <div className="grid gap-3 sm:grid-cols-2">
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
                    className={`flex items-start gap-3 rounded-xl border p-4 text-left transition-all ${
                      active
                        ? 'border-[#17283E] bg-white shadow-[0_8px_24px_rgba(23,40,62,0.08)] ring-1 ring-[#B38B52]/60'
                        : 'border-[#E8E4DC] bg-white/85 hover:border-[#B38B52]/60 hover:bg-white'
                    }`}
                  >
                    <div
                      className={`mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-lg ${
                        active
                          ? 'bg-[#17283E] text-white'
                          : 'bg-[#F6F1E7] text-[#7D5D2E]'
                      }`}
                    >
                      <Icon className="w-4 h-4" />
                    </div>
                    <div className="min-w-0">
                      <p className="text-xs font-semibold text-[#17283E]">
                        {opt.label}
                      </p>
                      <p className="mt-0.5 font-mono text-[10px] text-[#697586]">
                        {opt.roleHint}
                      </p>
                      {opt.restricted && (
                        <span className="mt-1.5 inline-block rounded border border-[#B94B47]/35 bg-[#FCF3F2] px-1.5 py-0.5 text-[9px] font-semibold uppercase tracking-wide text-[#B94B47]">
                          Restricted Clearance
                        </span>
                      )}
                    </div>
                  </button>
                );
              })}
            </div>

            <p className="rounded-xl border border-[#E8E4DC] bg-[#F6F1E7]/65 px-4 py-3 text-xs text-[#536170]">
              Selecting a workspace card never grants access to that domain. Roles,
              authorized domains, and restricted-data clearances are verified strictly
              by the backend from server-controlled Supabase{' '}
              <code className="font-mono text-[11px] text-[#17283E]">app_metadata</code>{' '}
              claims.
            </p>
          </section>

          <section className="rounded-2xl border border-[#E8E4DC] bg-white p-6 shadow-[0_12px_36px_rgba(23,40,62,0.06)] lg:col-span-5">
            <div className="mb-5 border-b border-[#EAE6DE] pb-3.5">
              <p className="text-[10px] font-mono font-semibold uppercase tracking-[0.14em] text-[#B38B52]">
                Signing in to
              </p>
              <h2 className="mt-0.5 font-brand text-base font-semibold text-[#17283E]">
                {activeOption.label}
              </h2>
            </div>

            {error && (
              <div
                role="alert"
                className="mb-4 flex items-start gap-2 rounded-xl border border-[#B94B47]/30 bg-[#FCF3F2] px-3.5 py-2.5 text-xs text-[#B94B47]"
              >
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
                <span>{error}</span>
              </div>
            )}

            <form onSubmit={handleSubmit} className="space-y-4">
              <div>
                <label
                  htmlFor="admin-email-input"
                  className="block text-xs font-medium text-[#17283E]"
                >
                  Verified Operator Email
                </label>
                <input
                  id="admin-email-input"
                  type="email"
                  required
                  autoComplete="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="operator@domain.gov.in"
                  className="mt-1.5 w-full rounded-xl border border-[#E8E4DC] bg-[#F8F7F3] px-3.5 py-2.5 text-sm text-[#17283E] focus:border-[#17283E] focus:bg-white focus:outline-none"
                />
              </div>

              <div>
                <label
                  htmlFor="admin-password-input"
                  className="block text-xs font-medium text-[#17283E]"
                >
                  Password
                </label>
                <input
                  id="admin-password-input"
                  type="password"
                  required
                  autoComplete="current-password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="••••••••••••"
                  className="mt-1.5 w-full rounded-xl border border-[#E8E4DC] bg-[#F8F7F3] px-3.5 py-2.5 text-sm text-[#17283E] focus:border-[#17283E] focus:bg-white focus:outline-none"
                />
              </div>

              <button
                type="submit"
                disabled={loading}
                className="w-full min-h-[44px] rounded-xl bg-[#17283E] hover:bg-[#1F3552] px-4 py-2.5 text-sm font-semibold text-white transition-colors disabled:opacity-60"
              >
                {loading ? 'Verifying credentials...' : 'Sign In to Authorized Workspace'}
              </button>
            </form>

            <details className="mt-5 rounded-xl border border-[#E8E4DC] bg-[#F8F7F3] p-3">
              <summary className="cursor-pointer text-[11px] font-medium text-[#697586]">
                Advanced: Verify existing Supabase JWT manually
              </summary>
              <form onSubmit={handleManualSubmit} className="mt-3 space-y-2">
                <textarea
                  rows={2}
                  value={tokenDraft}
                  onChange={(e) => setTokenDraft(e.target.value)}
                  placeholder="eyJhbGciOi..."
                  className="w-full rounded-lg border border-[#E8E4DC] bg-white px-3 py-2 font-mono text-[11px] text-[#17283E]"
                />
                <button
                  type="submit"
                  className="w-full rounded-lg border border-[#E8E4DC] bg-white px-3 py-1.5 text-xs font-semibold text-[#17283E] hover:bg-[#EAE6DE]/50"
                >
                  Verify Token
                </button>
              </form>
            </details>

            <div className="mt-4 flex items-center justify-between border-t border-[#EAE6DE] pt-3 text-[11px] text-[#697586]">
              <span>No mock accounts enabled</span>
              <span className="font-mono">v1.0</span>
            </div>
          </section>
        </div>
      </main>
    </div>
  );
};
