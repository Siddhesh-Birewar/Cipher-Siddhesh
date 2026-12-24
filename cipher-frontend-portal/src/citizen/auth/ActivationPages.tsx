import React, { useEffect, useMemo, useState } from 'react';
import { AlertCircle, CheckCircle2, Eye, EyeOff, Loader2, MailCheck } from 'lucide-react';
import { LanguageCode } from '../../types/cipher';
import { Button } from '../components/ui/Button';
import { Surface } from '../components/ui/Surface';
import { AUTH_COPY } from './authCopy';
import { useCitizenAuth } from './AuthContext';
import { supabase } from './supabaseClient';

function evaluatePasswordStrength(pw: string): { score: number; label: string; valid: boolean } {
  let score = 0;
  if (pw.length >= 8) score++;
  if (/[A-Z]/.test(pw)) score++;
  if (/[a-z]/.test(pw)) score++;
  if (/\d/.test(pw)) score++;
  if (/[^A-Za-z0-9]/.test(pw)) score++;
  const labels = ['Too short', 'Weak', 'Fair', 'Good', 'Strong', 'Very strong'];
  return {
    score,
    label: labels[score] || 'Weak',
    valid: pw.length >= 8 && /[A-Za-z]/.test(pw) && /\d/.test(pw),
  };
}

function extractCallbackParams(): Record<string, string> {
  const out: Record<string, string> = {};
  const q = new URLSearchParams(window.location.search);
  q.forEach((v, k) => {
    out[k] = v;
  });
  const hash = window.location.hash || '';
  const qIdx = hash.indexOf('?');
  if (qIdx !== -1) {
    const hq = new URLSearchParams(hash.slice(qIdx + 1));
    hq.forEach((v, k) => {
      out[k] = v;
    });
  }
  // Supabase implicit flow often appends #access_token=... after #/portal/auth/activate
  const tokenIdx = hash.indexOf('access_token=');
  if (tokenIdx !== -1) {
    const rawParams = hash.slice(tokenIdx);
    const hp = new URLSearchParams(rawParams);
    hp.forEach((v, k) => {
      out[k] = v;
    });
  }
  const errIdx = hash.indexOf('error=');
  if (errIdx !== -1) {
    const hp = new URLSearchParams(hash.slice(errIdx));
    hp.forEach((v, k) => {
      out[k] = v;
    });
  }
  return out;
}

export const ActivationPendingPage: React.FC<{
  language: LanguageCode;
  initialEmail?: string;
  initialMessage?: string;
  onNavigateLogin: () => void;
}> = ({ language, initialEmail = '', initialMessage, onNavigateLogin }) => {
  const copy = AUTH_COPY[language];
  const [email, setEmail] = useState(initialEmail);
  const [resending, setResending] = useState(false);
  const [statusMsg, setStatusMsg] = useState(initialMessage || copy.pendingBody);

  const handleResend = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!email.trim()) return;
    setResending(true);
    try {
      const resp = await fetch('/api/v1/citizen/auth/resend-activation', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email: email.trim().toLowerCase() }),
      });
      const data = await resp.json().catch(() => ({}));
      setStatusMsg(data?.message || 'If eligible, a new activation link has been sent.');
    } finally {
      setResending(false);
    }
  };

  return (
    <div className="max-w-[560px] mx-auto space-y-6">
      <Surface className="p-6 sm:p-8 space-y-5">
        <div className="flex items-start gap-3">
          <div className="w-10 h-10 rounded-full bg-[#EDF6F4] border border-[#287B69]/30 flex items-center justify-center shrink-0">
            <MailCheck className="w-5 h-5 text-[#1E6354]" aria-hidden="true" />
          </div>
          <div className="space-y-1">
            <h1 className="font-display text-xl sm:text-2xl font-bold text-[#17283E]">
              {copy.pendingTitle}
            </h1>
            <p className="text-sm text-[#536170] leading-relaxed">{statusMsg}</p>
          </div>
        </div>

        <form onSubmit={handleResend} className="pt-4 border-t border-[#EAE6DE] space-y-3">
          <label htmlFor="pending-resend-email" className="block text-xs font-medium text-[#536170]">
            Didn&apos;t receive the activation email?
          </label>
          <div className="flex flex-col sm:flex-row gap-2">
            <input
              id="pending-resend-email"
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder={copy.emailPlaceholder}
              className="flex-1 rounded-xl border border-[#D4CEC3] bg-[#FFFFFF] px-3.5 py-2 text-sm text-[#17283E]"
            />
            <Button type="submit" variant="secondary" disabled={resending}>
              {resending ? 'Sending...' : copy.resendActivationBtn}
            </Button>
          </div>
        </form>

        <div className="pt-2">
          <button
            type="button"
            onClick={onNavigateLogin}
            className="text-xs font-semibold text-[#17283E] underline underline-offset-2 hover:text-[#7D5D2E]"
          >
            {copy.backToLoginBtn}
          </button>
        </div>
      </Surface>
    </div>
  );
};

export const ActivateCallbackPage: React.FC<{
  language: LanguageCode;
  onContinuePortal: () => void;
  onNavigateLogin: () => void;
}> = ({ language, onContinuePortal, onNavigateLogin }) => {
  const copy = AUTH_COPY[language];
  const { refreshProfile } = useCitizenAuth();

  const [stage, setStage] = useState<'verifying' | 'ready' | 'invalid' | 'completed'>('verifying');
  const [linkError, setLinkError] = useState('');
  const [accessToken, setAccessToken] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [showPw, setShowPw] = useState(false);
  const [formError, setFormError] = useState('');
  const [saving, setSaving] = useState(false);
  const [resendEmail, setResendEmail] = useState('');
  const [resendMsg, setResendMsg] = useState('');

  const strength = useMemo(() => evaluatePasswordStrength(password), [password]);

  useEffect(() => {
    let active = true;
    const params = extractCallbackParams();

    async function verifyLink() {
      if (params.error || params.error_description) {
        if (!active) return;
        setLinkError(params.error_description || params.error || copy.invalidLinkBody);
        setStage('invalid');
        return;
      }

      if (params.access_token && params.refresh_token) {
        const { data, error } = await supabase.auth.setSession({
          access_token: params.access_token,
          refresh_token: params.refresh_token,
        });
        if (!active) return;
        if (error || !data.session?.access_token) {
          setLinkError(error?.message || copy.invalidLinkBody);
          setStage('invalid');
          return;
        }
        setAccessToken(data.session.access_token);
        setStage('ready');
        return;
      }

      if (params.token_hash && params.type) {
        const { data, error } = await supabase.auth.verifyOtp({
          token_hash: params.token_hash,
          type: params.type as 'invite' | 'signup' | 'email',
        });
        if (!active) return;
        if (error || !data.session?.access_token) {
          setLinkError(error?.message || copy.invalidLinkBody);
          setStage('invalid');
          return;
        }
        setAccessToken(data.session.access_token);
        setStage('ready');
        return;
      }

      if (params.code) {
        const { data, error } = await supabase.auth.exchangeCodeForSession(params.code);
        if (!active) return;
        if (error || !data.session?.access_token) {
          setLinkError(error?.message || copy.invalidLinkBody);
          setStage('invalid');
          return;
        }
        setAccessToken(data.session.access_token);
        setStage('ready');
        return;
      }

      const { data: existing } = await supabase.auth.getSession();
      if (!active) return;
      if (existing.session?.access_token && existing.session.user?.email_confirmed_at) {
        setAccessToken(existing.session.access_token);
        setStage('ready');
        return;
      }

      setLinkError(copy.invalidLinkBody);
      setStage('invalid');
    }

    verifyLink();
    return () => {
      active = false;
    };
  }, [copy.invalidLinkBody]);

  const handleSetPassword = async (e: React.FormEvent) => {
    e.preventDefault();
    setFormError('');
    if (!strength.valid) {
      setFormError('Password must be at least 8 characters and include letters and numbers.');
      return;
    }
    if (password !== confirmPassword) {
      setFormError('Passwords do not match.');
      return;
    }

    setSaving(true);
    try {
      const { data, error } = await supabase.auth.updateUser({ password });
      if (error) {
        setFormError(error.message || 'Unable to set password. Please try again.');
        return;
      }
      const token = (await supabase.auth.getSession()).data.session?.access_token || accessToken;
      if (token) {
        await fetch('/api/v1/citizen/auth/activate-complete', {
          method: 'POST',
          headers: { Authorization: `Bearer ${token}` },
        });
        await refreshProfile(token);
      } else if (data.user) {
        await refreshProfile();
      }
      setStage('completed');
    } catch {
      setFormError('Unable to complete activation right now. Please try again.');
    } finally {
      setSaving(false);
    }
  };

  const handleResend = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!resendEmail.trim()) return;
    const resp = await fetch('/api/v1/citizen/auth/resend-activation', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email: resendEmail.trim().toLowerCase() }),
    });
    const data = await resp.json().catch(() => ({}));
    setResendMsg(data?.message || 'If eligible, a new activation link has been sent.');
  };

  return (
    <div className="max-w-[520px] mx-auto">
      <Surface className="p-6 sm:p-8 space-y-5">
        {stage === 'verifying' && (
          <div className="flex items-center gap-3 text-sm text-[#536170]">
            <Loader2 className="w-5 h-5 animate-spin text-[#7D5D2E]" aria-hidden="true" />
            <span>Verifying your email activation link...</span>
          </div>
        )}

        {stage === 'invalid' && (
          <div className="space-y-4">
            <div className="flex items-start gap-2.5 text-[#9E3633]">
              <AlertCircle className="w-5 h-5 shrink-0 mt-0.5" aria-hidden="true" />
              <div>
                <h1 className="font-display text-xl font-bold text-[#17283E]">{copy.invalidLinkTitle}</h1>
                <p className="text-sm text-[#536170] mt-1">{linkError || copy.invalidLinkBody}</p>
              </div>
            </div>
            <form onSubmit={handleResend} className="space-y-3 pt-2 border-t border-[#EAE6DE]">
              <input
                type="email"
                required
                value={resendEmail}
                onChange={(e) => setResendEmail(e.target.value)}
                placeholder={copy.emailPlaceholder}
                className="w-full rounded-xl border border-[#D4CEC3] bg-[#FFFFFF] px-3.5 py-2.5 text-sm text-[#17283E]"
              />
              <Button type="submit" variant="secondary" className="w-full">
                {copy.resendActivationBtn}
              </Button>
              {resendMsg && <p className="text-xs text-[#1E6354]">{resendMsg}</p>}
            </form>
            <button
              type="button"
              onClick={onNavigateLogin}
              className="text-xs font-semibold text-[#17283E] underline underline-offset-2"
            >
              {copy.backToLoginBtn}
            </button>
          </div>
        )}

        {stage === 'ready' && (
          <form onSubmit={handleSetPassword} className="space-y-4">
            <div>
              <h1 className="font-display text-2xl font-bold text-[#17283E]">{copy.activateTitle}</h1>
              <p className="text-sm text-[#536170] mt-1">{copy.activateSubtitle}</p>
            </div>

            {formError && (
              <div role="alert" className="rounded-xl border border-[#B94B47]/40 bg-[#FCF3F2] px-3.5 py-2.5 text-xs text-[#9E3633]">
                {formError}
              </div>
            )}

            <div>
              <label htmlFor="act-pw" className="block text-sm font-medium text-[#17283E] mb-1.5">
                {copy.newPasswordLabel}
              </label>
              <div className="relative">
                <input
                  id="act-pw"
                  type={showPw ? 'text' : 'password'}
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="w-full rounded-xl border border-[#D4CEC3] bg-[#FFFFFF] pl-3.5 pr-16 py-2.5 text-sm text-[#17283E]"
                />
                <button
                  type="button"
                  onClick={() => setShowPw((v) => !v)}
                  className="absolute right-2.5 top-1/2 -translate-y-1/2 text-xs text-[#536170] px-2 py-1"
                >
                  {showPw ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                </button>
              </div>
              <div className="mt-2 flex items-center justify-between text-xs">
                <div className="flex-1 h-1.5 bg-[#EAE6DE] rounded-full overflow-hidden mr-3">
                  <div
                    className={`h-full transition-all ${
                      strength.score >= 4 ? 'bg-[#1E6354]' : strength.score >= 2 ? 'bg-[#C58A25]' : 'bg-[#B94B47]'
                    }`}
                    style={{ width: `${Math.min(100, strength.score * 20)}%` }}
                  />
                </div>
                <span className="text-[#536170] font-medium">{strength.label}</span>
              </div>
            </div>

            <div>
              <label htmlFor="act-pw-confirm" className="block text-sm font-medium text-[#17283E] mb-1.5">
                {copy.confirmPasswordLabel}
              </label>
              <input
                id="act-pw-confirm"
                type={showPw ? 'text' : 'password'}
                required
                value={confirmPassword}
                onChange={(e) => setConfirmPassword(e.target.value)}
                className="w-full rounded-xl border border-[#D4CEC3] bg-[#FFFFFF] px-3.5 py-2.5 text-sm text-[#17283E]"
              />
            </div>

            <Button type="submit" disabled={saving} className="w-full min-h-[46px]">
              {saving ? copy.settingPassword : copy.setPasswordBtn}
            </Button>
          </form>
        )}

        {stage === 'completed' && (
          <div className="space-y-4">
            <div className="flex items-start gap-3">
              <CheckCircle2 className="w-6 h-6 text-[#1E6354] shrink-0 mt-0.5" aria-hidden="true" />
              <div>
                <h1 className="font-display text-2xl font-bold text-[#17283E]">{copy.activationSuccessTitle}</h1>
                <p className="text-sm text-[#536170] mt-1">{copy.activationSuccessBody}</p>
              </div>
            </div>
            <Button type="button" onClick={onContinuePortal} className="w-full min-h-[46px]">
              {copy.continuePortalBtn}
            </Button>
          </div>
        )}
      </Surface>
    </div>
  );
};

export const ForgotPasswordPage: React.FC<{
  language: LanguageCode;
  onNavigateLogin: () => void;
}> = ({ language, onNavigateLogin }) => {
  const copy = AUTH_COPY[language];
  const [email, setEmail] = useState('');
  const [sending, setSending] = useState(false);
  const [sentMessage, setSentMessage] = useState('');

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const clean = email.trim().toLowerCase();
    if (!clean) return;
    setSending(true);
    try {
      const redirectTo = `${window.location.origin}/#/portal/auth/reset-password`;
      await supabase.auth.resetPasswordForEmail(clean, { redirectTo });
    } finally {
      // Privacy-preserving constant response
      setSentMessage(
        'If an active account exists for that email address, a password reset link has been sent.'
      );
      setSending(false);
    }
  };

  return (
    <div className="max-w-[480px] mx-auto">
      <Surface className="p-6 sm:p-8 space-y-5">
        <div>
          <h1 className="font-display text-2xl font-bold text-[#17283E]">{copy.forgotTitle}</h1>
          <p className="text-sm text-[#536170] mt-1">{copy.forgotSubtitle}</p>
        </div>

        {sentMessage && (
          <div className="rounded-xl border border-[#287B69]/30 bg-[#EDF6F4] px-4 py-3 text-sm text-[#1E6354]">
            {sentMessage}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label htmlFor="forgot-email" className="block text-sm font-medium text-[#17283E] mb-1.5">
              {copy.emailLabel}
            </label>
            <input
              id="forgot-email"
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder={copy.emailPlaceholder}
              className="w-full rounded-xl border border-[#D4CEC3] bg-[#FFFFFF] px-3.5 py-2.5 text-sm text-[#17283E]"
            />
          </div>
          <Button type="submit" disabled={sending} className="w-full min-h-[46px]">
            {sending ? 'Sending...' : copy.sendResetBtn}
          </Button>
        </form>

        <button
          type="button"
          onClick={onNavigateLogin}
          className="text-xs font-semibold text-[#17283E] underline underline-offset-2"
        >
          {copy.backToLoginBtn}
        </button>
      </Surface>
    </div>
  );
};

export const ResetPasswordPage: React.FC<{
  language: LanguageCode;
  onNavigateLogin: () => void;
}> = ({ language, onNavigateLogin }) => {
  const copy = AUTH_COPY[language];
  const [stage, setStage] = useState<'verifying' | 'ready' | 'invalid' | 'done'>('verifying');
  const [password, setPassword] = useState('');
  const [confirm, setConfirm] = useState('');
  const [errorMsg, setErrorMsg] = useState('');
  const [saving, setSaving] = useState(false);

  const strength = useMemo(() => evaluatePasswordStrength(password), [password]);

  useEffect(() => {
    let active = true;
    const params = extractCallbackParams();
    async function init() {
      if (params.access_token && params.refresh_token) {
        const { error } = await supabase.auth.setSession({
          access_token: params.access_token,
          refresh_token: params.refresh_token,
        });
        if (!active) return;
        setStage(error ? 'invalid' : 'ready');
        return;
      }
      if (params.token_hash && params.type) {
        const { error } = await supabase.auth.verifyOtp({
          token_hash: params.token_hash,
          type: 'recovery',
        });
        if (!active) return;
        setStage(error ? 'invalid' : 'ready');
        return;
      }
      const { data } = await supabase.auth.getSession();
      if (!active) return;
      setStage(data.session ? 'ready' : 'invalid');
    }
    init();
    return () => {
      active = false;
    };
  }, []);

  const handleUpdate = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMsg('');
    if (!strength.valid) {
      setErrorMsg('Password must be at least 8 characters and include letters and numbers.');
      return;
    }
    if (password !== confirm) {
      setErrorMsg('Passwords do not match.');
      return;
    }
    setSaving(true);
    try {
      const { error } = await supabase.auth.updateUser({ password });
      if (error) {
        setErrorMsg(error.message || 'Unable to reset password.');
        return;
      }
      await supabase.auth.signOut();
      setStage('done');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="max-w-[480px] mx-auto">
      <Surface className="p-6 sm:p-8 space-y-5">
        {stage === 'verifying' && <p className="text-sm text-[#536170]">Verifying reset link...</p>}
        {stage === 'invalid' && (
          <div className="space-y-3">
            <h1 className="font-display text-xl font-bold text-[#17283E]">{copy.invalidLinkTitle}</h1>
            <p className="text-sm text-[#536170]">Please request a new password reset link.</p>
            <Button type="button" onClick={onNavigateLogin}>{copy.backToLoginBtn}</Button>
          </div>
        )}
        {stage === 'ready' && (
          <form onSubmit={handleUpdate} className="space-y-4">
            <div>
              <h1 className="font-display text-2xl font-bold text-[#17283E]">{copy.resetTitle}</h1>
              <p className="text-sm text-[#536170] mt-1">{copy.resetSubtitle}</p>
            </div>
            {errorMsg && (
              <div role="alert" className="rounded-xl border border-[#B94B47]/40 bg-[#FCF3F2] px-3.5 py-2.5 text-xs text-[#9E3633]">
                {errorMsg}
              </div>
            )}
            <div>
              <label htmlFor="reset-pw" className="block text-sm font-medium text-[#17283E] mb-1.5">
                {copy.newPasswordLabel}
              </label>
              <input
                id="reset-pw"
                type="password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="w-full rounded-xl border border-[#D4CEC3] bg-[#FFFFFF] px-3.5 py-2.5 text-sm text-[#17283E]"
              />
            </div>
            <div>
              <label htmlFor="reset-pw-c" className="block text-sm font-medium text-[#17283E] mb-1.5">
                {copy.confirmPasswordLabel}
              </label>
              <input
                id="reset-pw-c"
                type="password"
                required
                value={confirm}
                onChange={(e) => setConfirm(e.target.value)}
                className="w-full rounded-xl border border-[#D4CEC3] bg-[#FFFFFF] px-3.5 py-2.5 text-sm text-[#17283E]"
              />
            </div>
            <Button type="submit" disabled={saving} className="w-full min-h-[46px]">
              {saving ? 'Updating...' : copy.updatePasswordBtn}
            </Button>
          </form>
        )}
        {stage === 'done' && (
          <div className="space-y-4">
            <h1 className="font-display text-xl font-bold text-[#17283E]">Password updated successfully</h1>
            <p className="text-sm text-[#536170]">You can now sign in with your new password.</p>
            <Button type="button" onClick={onNavigateLogin} className="w-full">
              {copy.backToLoginBtn}
            </Button>
          </div>
        )}
      </Surface>
    </div>
  );
};
