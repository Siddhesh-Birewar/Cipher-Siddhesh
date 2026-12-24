import React, { useEffect, useState } from 'react';
import {
  AlertCircle,
  ArrowRight,
  CheckCircle2,
  Eye,
  EyeOff,
  Loader2,
  Lock,
} from 'lucide-react';
import { LanguageCode } from '../../types/cipher';
import { Button } from '../components/ui/Button';
import { AUTH_COPY } from './authCopy';
import { useCitizenAuth } from './AuthContext';
import { AuthFingerprint } from './AuthFingerprint';
import { localLogin } from './localAuthClient';
import { supabase } from './supabaseClient';

interface LoginPageProps {
  language: LanguageCode;
  nextSubPath: string;
  onSuccessNavigate: (subPath: string) => void;
  onNavigateRegister: () => void;
  onNavigateForgotPassword: () => void;
}

export const LoginPage: React.FC<LoginPageProps> = ({
  language,
  nextSubPath,
  onSuccessNavigate,
  onNavigateRegister,
  onNavigateForgotPassword,
}) => {
  const copy = AUTH_COPY[language];
  const { refreshProfile, localAuthEnabled, applyLocalSession } = useCitizenAuth();

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [errorMsg, setErrorMsg] = useState('');
  const [emailError, setEmailError] = useState('');
  const [passwordError, setPasswordError] = useState('');
  const [needsActivation, setNeedsActivation] = useState(false);
  const [resendStatus, setResendStatus] = useState('');
  const [isDesktop, setIsDesktop] = useState<boolean>(() =>
    typeof window !== 'undefined' && typeof window.matchMedia === 'function'
      ? window.matchMedia('(min-width: 1024px)').matches
      : true
  );

  useEffect(() => {
    if (typeof window === 'undefined' || typeof window.matchMedia !== 'function') return;
    const mq = window.matchMedia('(min-width: 1024px)');
    const onChange = () => setIsDesktop(mq.matches);
    onChange();
    mq.addEventListener('change', onChange);
    return () => mq.removeEventListener('change', onChange);
  }, []);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (submitting) return;

    setErrorMsg('');
    setEmailError('');
    setPasswordError('');
    setNeedsActivation(false);
    setResendStatus('');

    const cleanEmail = email.trim().toLowerCase();
    let hasValidationError = false;

    if (!cleanEmail) {
      setEmailError('Please enter your email address.');
      hasValidationError = true;
    } else if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(cleanEmail)) {
      setEmailError('Please enter a valid email address.');
      hasValidationError = true;
    }

    if (!password) {
      setPasswordError('Please enter your password.');
      hasValidationError = true;
    }

    if (hasValidationError) {
      setErrorMsg('Please check the highlighted fields and try again.');
      return;
    }

    setSubmitting(true);
    try {
      if (localAuthEnabled) {
        const { session: ls, error: localErr } = await localLogin({ email: cleanEmail, password });
        if (localErr || !ls) {
          setErrorMsg('Invalid email address or password. Please check your credentials and try again.');
          return;
        }
        applyLocalSession(ls);
        onSuccessNavigate(nextSubPath);
        return;
      }

      const { data, error } = await supabase.auth.signInWithPassword({
        email: cleanEmail,
        password,
      });

      if (error) {
        const msg = (error.message || '').toLowerCase();
        if (msg.includes('email not confirmed') || msg.includes('not confirmed')) {
          setNeedsActivation(true);
          setErrorMsg(copy.unverifiedBanner);
        } else {
          // Generic authentication error (never expose whether email exists)
          setErrorMsg(
            'Invalid email address or password. Please check your credentials and try again.'
          );
        }
        return;
      }

      if (!data.session?.user?.email_confirmed_at) {
        await supabase.auth.signOut();
        setNeedsActivation(true);
        setErrorMsg(copy.unverifiedBanner);
        return;
      }

      await refreshProfile(data.session.access_token);
      onSuccessNavigate(nextSubPath);
    } catch {
      setErrorMsg('Unable to sign in right now. Please check your connection and try again.');
    } finally {
      setSubmitting(false);
    }
  };

  const handleResendActivation = async () => {
    setResendStatus('');
    const cleanEmail = email.trim().toLowerCase();
    if (!cleanEmail) return;
    try {
      const resp = await fetch('/api/v1/citizen/auth/resend-activation', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email: cleanEmail }),
      });
      const data = await resp.json().catch(() => ({}));
      setResendStatus(data?.message || 'If eligible, a new activation link has been sent.');
    } catch {
      setResendStatus('Unable to resend activation email right now.');
    }
  };


  return (
    <div className="w-full max-w-[1120px] mx-auto grid grid-cols-1 lg:grid-cols-[minmax(0,1fr)_minmax(420px,456px)] gap-6 lg:gap-14 xl:gap-20 items-center">
      {/* Left Column — Procedural 3D Fingerprint & Institutional Identity (single WebGL instance) */}
      <section
        aria-label={copy.portalEyebrow}
        className="flex flex-col items-center lg:items-start text-center lg:text-left justify-center pt-1 pb-1 lg:py-4"
      >
        <div className="w-full max-w-[360px] flex flex-col items-center lg:items-start">
          <div className="w-[116px] h-[132px] sm:w-[136px] sm:h-[154px] lg:w-[270px] lg:h-[310px] xl:w-[300px] xl:h-[340px] lg:-ml-4 mb-2 lg:mb-6">
            <AuthFingerprint compact={!isDesktop} className="w-full h-full" />
          </div>

          <div className="flex items-center gap-2.5 lg:mb-3">
            <span className="hidden lg:inline-block w-6 h-px bg-[var(--citizen-brass)]" aria-hidden="true" />
            <p className="font-mono text-[10.5px] lg:text-[11px] font-semibold uppercase tracking-[0.18em] text-[var(--citizen-brass-text)] devanagari-safe">
              {copy.portalEyebrow}
            </p>
          </div>

          <h2 className="hidden lg:block font-display text-[36px] xl:text-[42px] font-bold tracking-[-0.025em] leading-[1.12] text-[var(--citizen-navy)] devanagari-safe">
            {copy.identityHeadline}
          </h2>

          <p className="hidden lg:block mt-3 text-base xl:text-[17px] text-[var(--citizen-text-secondary)] leading-relaxed devanagari-safe">
            {copy.identitySubtitle}
          </p>
        </div>
      </section>

      {/* Right Column — Primary Authentication Card */}
      <section aria-labelledby="citizen-login-heading" className="w-full max-w-[456px] mx-auto lg:mx-0">
        <div className="rounded-[16px] border border-[#E2DDD3] bg-[#FDFCF9]/94 shadow-[0_10px_36px_rgba(23,40,62,0.06)] p-6 sm:p-8 lg:p-9 space-y-6">
          <div className="space-y-1.5">
            <h1
              id="citizen-login-heading"
              className="font-display text-[26px] sm:text-[30px] font-bold tracking-[-0.02em] leading-[1.18] text-[var(--citizen-navy)] devanagari-safe"
            >
              {copy.loginTitle}
            </h1>
            <p className="text-[14.5px] sm:text-[15px] text-[var(--citizen-text-secondary)] leading-relaxed devanagari-safe">
              {copy.loginSubtitle}
            </p>
          </div>

          {localAuthEnabled && (
            <div className="rounded-[10px] border border-[#D4CEC3] bg-[#F8F7F3] px-3.5 py-2.5 text-xs text-[#536170]">
              <span className="font-semibold text-[#17283E]">Local development mode:</span>{' '}
              Sign in with a local PostgreSQL account.
            </div>
          )}

          {errorMsg && (
            <div
              role="alert"
              aria-live="assertive"
              className="rounded-[10px] border border-[var(--citizen-error-border)] bg-[var(--citizen-error-bg)] px-4 py-3 text-sm text-[var(--citizen-error-text)] space-y-2"
            >
              <div className="flex items-start gap-2.5">
                <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" aria-hidden="true" />
                <span className="leading-snug">{errorMsg}</span>
              </div>
              {needsActivation && (
                <button
                  type="button"
                  onClick={handleResendActivation}
                  className="text-xs font-semibold underline underline-offset-2 text-[var(--citizen-navy)] hover:text-[var(--citizen-brass-text)]"
                >
                  {copy.resendActivationBtn}
                </button>
              )}
            </div>
          )}

          {resendStatus && (
            <div
              role="status"
              aria-live="polite"
              className="rounded-[10px] border border-[var(--citizen-success-border)] bg-[var(--citizen-success-bg)] px-4 py-3 text-xs text-[var(--citizen-success-text)] flex items-start gap-2"
            >
              <CheckCircle2 className="w-4 h-4 shrink-0 mt-0.5" aria-hidden="true" />
              <span>{resendStatus}</span>
            </div>
          )}

          <form onSubmit={handleSubmit} noValidate className="space-y-5">
            <div>
              <label
                htmlFor="login-email"
                className="block text-sm font-semibold text-[var(--citizen-navy)] mb-2 devanagari-safe"
              >
                {copy.emailLabel}
              </label>
              <input
                id="login-email"
                name="email"
                type="email"
                inputMode="email"
                required
                autoComplete="email"
                value={email}
                onChange={(e) => {
                  setEmail(e.target.value);
                  if (emailError) setEmailError('');
                }}
                aria-invalid={Boolean(emailError)}
                aria-describedby={emailError ? 'login-email-error' : undefined}
                placeholder={copy.emailPlaceholder}
                className={`w-full min-h-[50px] rounded-[10px] border bg-[#FFFFFF] px-4 py-3 text-base sm:text-[15px] text-[var(--citizen-navy)] placeholder:text-[#7A8491] transition-colors focus:outline-none focus:ring-2 ${
                  emailError
                    ? 'border-[#B94B47] focus:border-[#B94B47] focus:ring-[#B94B47]/20'
                    : 'border-[#D4CEC3] hover:border-[#B5AFA4] focus:border-[var(--citizen-navy)] focus:ring-[var(--citizen-navy)]/15'
                }`}
              />
              {emailError && (
                <p id="login-email-error" className="mt-1.5 text-xs font-medium text-[var(--citizen-error-text)]">
                  {emailError}
                </p>
              )}
            </div>

            <div>
              <label
                htmlFor="login-password"
                className="block text-sm font-semibold text-[var(--citizen-navy)] mb-2 devanagari-safe"
              >
                {copy.passwordLabel}
              </label>
              <div className="relative">
                <input
                  id="login-password"
                  name="password"
                  type={showPassword ? 'text' : 'password'}
                  required
                  autoComplete="current-password"
                  value={password}
                  onChange={(e) => {
                    setPassword(e.target.value);
                    if (passwordError) setPasswordError('');
                  }}
                  aria-invalid={Boolean(passwordError)}
                  aria-describedby={passwordError ? 'login-password-error' : undefined}
                  placeholder={copy.passwordPlaceholder}
                  className={`w-full min-h-[50px] rounded-[10px] border bg-[#FFFFFF] pl-4 pr-20 py-3 text-base sm:text-[15px] text-[var(--citizen-navy)] placeholder:text-[#7A8491] transition-colors focus:outline-none focus:ring-2 ${
                    passwordError
                      ? 'border-[#B94B47] focus:border-[#B94B47] focus:ring-[#B94B47]/20'
                      : 'border-[#D4CEC3] hover:border-[#B5AFA4] focus:border-[var(--citizen-navy)] focus:ring-[var(--citizen-navy)]/15'
                  }`}
                />
                <button
                  type="button"
                  onClick={() => setShowPassword((v) => !v)}
                  aria-pressed={showPassword}
                  aria-label={showPassword ? copy.hidePassword : copy.showPassword}
                  className="absolute right-2 top-1/2 -translate-y-1/2 inline-flex items-center gap-1 min-h-[36px] px-2.5 rounded-[7px] text-xs font-semibold text-[var(--citizen-text-secondary)] hover:text-[var(--citizen-navy)] hover:bg-[var(--citizen-stone)]/60 transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-[var(--citizen-focus-ring)]"
                >
                  {showPassword ? (
                    <EyeOff className="w-4 h-4 shrink-0" aria-hidden="true" />
                  ) : (
                    <Eye className="w-4 h-4 shrink-0" aria-hidden="true" />
                  )}
                  <span>{showPassword ? copy.hidePassword : copy.showPassword}</span>
                </button>
              </div>
              <div className="mt-2 flex items-center justify-between gap-2">
                {passwordError ? (
                  <p id="login-password-error" className="text-xs font-medium text-[var(--citizen-error-text)]">
                    {passwordError}
                  </p>
                ) : (
                  <span />
                )}
                <button
                  type="button"
                  onClick={onNavigateForgotPassword}
                  className="text-[13px] font-medium text-[var(--citizen-brass-text)] hover:text-[var(--citizen-navy)] hover:underline underline-offset-2 transition-colors rounded px-0.5 py-0.5"
                >
                  {copy.forgotPasswordLink}
                </button>
              </div>
            </div>

            <Button
              type="submit"
              disabled={submitting}
              fullWidth
              className="min-h-[50px] text-[15px] rounded-[10px]"
            >
              {submitting ? (
                <span className="inline-flex items-center gap-2">
                  <Loader2 className="w-4 h-4 animate-spin" aria-hidden="true" />
                  <span>{copy.loggingIn}</span>
                </span>
              ) : (
                <span className="inline-flex items-center gap-2">
                  <span>{copy.loginBtn}</span>
                  <ArrowRight
                    className="w-4 h-4 transition-transform duration-150 group-hover:translate-x-0.5"
                    aria-hidden="true"
                  />
                </span>
              )}
            </Button>

            <p className="text-xs text-[var(--citizen-text-muted)] flex items-start gap-2 leading-relaxed">
              <Lock className="w-3.5 h-3.5 text-[var(--citizen-brass-text)] shrink-0 mt-0.5" aria-hidden="true" />
              <span>{copy.rememberSessionNote}</span>
            </p>
          </form>

          <div className="pt-5 border-t border-[#E6E0D6] space-y-3">
            <p className="text-center text-[13.5px] font-medium text-[var(--citizen-text-secondary)] devanagari-safe">
              {copy.noAccountPrompt}
            </p>
            <Button
              type="button"
              variant="secondary"
              fullWidth
              onClick={onNavigateRegister}
              className="min-h-[48px] text-[14.5px] rounded-[10px] border-[#C9B798] hover:border-[var(--citizen-brass)] bg-transparent hover:bg-[#F4EDE1]/65 text-[var(--citizen-navy)]"
            >
              {copy.createAccountLink}
            </Button>
          </div>
        </div>
      </section>
    </div>
  );
};
