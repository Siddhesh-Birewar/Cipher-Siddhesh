import React, { useState } from 'react';
import {
  Activity,
  AlertCircle,
  ArrowLeft,
  Eye,
  Lock,
  ShieldCheck,
} from 'lucide-react';
import { CipherLogoMark } from '../components/BrandMark';
import { SiteArchitecturalCanvas } from '../components/SiteArchitecturalCanvas';
import { DeveloperApiError, loginDeveloper } from './developerApi';
import type { DeveloperSession } from './developerTypes';

export interface DeveloperLoginPageProps {
  onAuthenticated: (session: DeveloperSession) => void;
  onReturnToLanding: () => void;
}

export const DeveloperLoginPage: React.FC<DeveloperLoginPageProps> = ({
  onAuthenticated,
  onReturnToLanding,
}) => {
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<{ message: string; code?: string } | null>(null);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const session = await loginDeveloper(username.trim(), password);
      setPassword('');
      onAuthenticated(session);
    } catch (err) {
      if (err instanceof DeveloperApiError) {
        setError({ message: err.message, code: err.code });
      } else {
        setError({ message: 'Unable to reach CIPHER backend service.' });
      }
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="relative min-h-screen overflow-x-clip text-[#17283E] flex flex-col">
      <SiteArchitecturalCanvas mode="welcome" />
      <header className="relative z-20 bg-transparent border-0 shadow-none backdrop-blur-none">
        <div className="max-w-[1200px] mx-auto px-5 sm:px-8 h-[72px] flex items-center justify-between gap-4">
          <button
            type="button"
            onClick={onReturnToLanding}
            className="flex items-center gap-2.5 text-[#17283E] hover:opacity-85 transition-opacity"
          >
            <CipherLogoMark size={34} />
            <span className="font-brand text-[17px] font-extrabold tracking-[0.14em]">CIPHER</span>
            <span className="hidden sm:inline-block h-4 w-px bg-[#D9D3C7] mx-1" />
            <span className="hidden sm:inline-block font-mono text-[11px] uppercase tracking-[0.16em] text-[#8A6836]">
              Developer Observatory
            </span>
          </button>

          <button
            type="button"
            onClick={onReturnToLanding}
            className="inline-flex items-center gap-1.5 px-3.5 min-h-[40px] rounded-xl border border-[#E8E4DC] bg-white hover:bg-[#F6F1E7] text-[13px] font-medium text-[#17283E] transition-colors"
          >
            <ArrowLeft className="w-4 h-4" />
            Back to CIPHER
          </button>
        </div>
      </header>

      <main className="relative z-10 flex-1 flex items-center justify-center px-5 py-12">
        <div className="w-full max-w-[460px]">
          <div className="rounded-3xl border border-[#E8E4DC] bg-white p-7 sm:p-9 shadow-[0_24px_60px_rgba(23,40,62,0.06)]">
            <div className="flex items-center gap-3 mb-5">
              <div className="w-11 h-11 rounded-2xl bg-[#17283E] text-[#D8BD91] flex items-center justify-center">
                <Activity className="w-5 h-5" />
              </div>
              <div>
                <p className="font-mono text-[11px] uppercase tracking-[0.16em] text-[#8A6836]">
                  Read-Only Trace Layer
                </p>
                <h1 className="font-display text-[22px] font-bold tracking-tight text-[#17283E]">
                  Developer Observatory
                </h1>
              </div>
            </div>

            <div className="mb-6 rounded-2xl border border-[#E8DFCE] bg-[#FBF8F1] px-4 py-3 text-[12.5px] leading-relaxed text-[#4F5D71] flex items-start gap-2.5">
              <Eye className="w-4 h-4 text-[#8A6836] shrink-0 mt-0.5" />
              <span>
                Inspect live and historical multi-agent execution, redacted JSON payloads, policy
                decisions, and system readiness. This session is strictly{' '}
                <strong className="text-[#17283E]">read-only</strong> and cannot modify grievances
                or access administrator actions.
              </span>
            </div>

            {error && (
              <div
                role="alert"
                className="mb-5 rounded-2xl border border-[#E7C6C4] bg-[#FCF3F2] px-4 py-3 text-[13px] text-[#8B2F2B] flex items-start gap-2.5"
              >
                <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
                <div>
                  {error.code && (
                    <p className="font-mono text-[10.5px] uppercase tracking-[0.12em] font-semibold mb-0.5">
                      {error.code}
                    </p>
                  )}
                  <p>{error.message}</p>
                </div>
              </div>
            )}

            <form onSubmit={handleSubmit} className="space-y-4">
              <div>
                <label
                  htmlFor="dev-username"
                  className="block font-mono text-[11px] uppercase tracking-[0.14em] text-[#4F5D71] mb-1.5"
                >
                  Developer Username
                </label>
                <input
                  id="dev-username"
                  type="text"
                  autoComplete="username"
                  required
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                  placeholder="Enter configured username"
                  className="w-full h-11 rounded-xl border border-[#DCD6C9] bg-[#FBFBF9] px-3.5 text-[14px] text-[#17283E] placeholder:text-[#8E98A6] focus:outline-none focus:border-[#B38B52] focus:ring-2 focus:ring-[#B38B52]/20"
                />
              </div>

              <div>
                <label
                  htmlFor="dev-password"
                  className="block font-mono text-[11px] uppercase tracking-[0.14em] text-[#4F5D71] mb-1.5"
                >
                  Password
                </label>
                <input
                  id="dev-password"
                  type="password"
                  autoComplete="current-password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Enter configured password"
                  className="w-full h-11 rounded-xl border border-[#DCD6C9] bg-[#FBFBF9] px-3.5 text-[14px] text-[#17283E] placeholder:text-[#8E98A6] focus:outline-none focus:border-[#B38B52] focus:ring-2 focus:ring-[#B38B52]/20"
                />
              </div>

              <button
                type="submit"
                disabled={loading}
                className="w-full h-11 rounded-xl bg-[#17283E] hover:bg-[#1F3552] disabled:opacity-60 text-white text-[14px] font-semibold inline-flex items-center justify-center gap-2 transition-colors mt-2"
              >
                <Lock className="w-4 h-4 text-[#D8BD91]" />
                {loading ? 'Verifying with Server...' : 'Sign In to Observatory'}
              </button>
            </form>

            <div className="mt-6 pt-5 border-t border-[#ECE7DD] flex items-center justify-between text-[11.5px] text-[#697586]">
              <span className="inline-flex items-center gap-1.5">
                <ShieldCheck className="w-3.5 h-3.5 text-[#287B69]" />
                Argon2id · HttpOnly Session
              </span>
              <span className="font-mono text-[10.5px] uppercase tracking-[0.12em]">
                No public signup
              </span>
            </div>
          </div>
        </div>
      </main>
    </div>
  );
};
