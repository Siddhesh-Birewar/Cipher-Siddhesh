import React, { useCallback, useEffect, useState } from 'react';
import {
  AlertTriangle,
  Check,
  CheckCircle2,
  Copy,
  ExternalLink,
  History,
  Lock,
  Mail,
  MessageCircle,
  Send,
  ShieldAlert,
  X,
} from 'lucide-react';
import {
  AdminApiError,
  fetchCaseCommunication,
  sendCaseCommunication,
} from './adminApi';
import type {
  CommunicationChannelInfo,
  CommunicationContext,
} from './adminTypes';

export interface AdminCommunicateModalProps {
  grievanceId: string | null;
  token: string;
  onClose: () => void;
  onSent?: () => void;
}

const DELIVERY_BADGE: Record<string, string> = {
  SENT: 'bg-emerald-50 text-emerald-800 border-emerald-200',
  DELIVERED: 'bg-emerald-50 text-emerald-800 border-emerald-200',
  EXTERNAL_APP_OPENED: 'bg-amber-50 text-amber-800 border-amber-200',
  NOT_CONFIGURED: 'bg-slate-100 text-slate-700 border-slate-300',
  FAILED: 'bg-rose-50 text-rose-800 border-rose-200',
  SIMULATED_SENT: 'bg-indigo-50 text-indigo-800 border-indigo-200',
};

function channelIcon(ch: CommunicationChannelInfo['channel']) {
  if (ch === 'email') return Mail;
  if (ch === 'whatsapp') return MessageCircle;
  return Send;
}

function fmtDate(iso: string | null | undefined): string {
  if (!iso) return '—';
  try {
    return new Date(iso).toLocaleString('en-IN', {
      day: '2-digit',
      month: 'short',
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    });
  } catch {
    return iso;
  }
}

export const AdminCommunicateModal: React.FC<AdminCommunicateModalProps> = ({
  grievanceId,
  token,
  onClose,
  onSent,
}) => {
  const [ctx, setCtx] = useState<CommunicationContext | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [selectedChannel, setSelectedChannel] = useState<'email' | 'whatsapp' | 'telegram'>('email');
  const [selectedTemplateId, setSelectedTemplateId] = useState<string>('acknowledgement');
  const [subject, setSubject] = useState('');
  const [message, setMessage] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);
  const [actionSuccess, setActionSuccess] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);

  const loadContext = useCallback(
    (signal?: AbortSignal) => {
      if (!grievanceId) return;
      setLoading(true);
      setError(null);
      fetchCaseCommunication(token, grievanceId, signal)
        .then((res) => {
          setCtx(res);
          const firstAvail = res.channels.find((c) => c.available)?.channel ?? 'email';
          setSelectedChannel(firstAvail);
          const firstTpl = res.templates[0];
          if (firstTpl) {
            setSelectedTemplateId(firstTpl.template_id);
            setSubject(firstTpl.subject);
            setMessage(firstTpl.body);
          }
        })
        .catch((err) => {
          if (signal?.aborted) return;
          setError(err instanceof Error ? err.message : 'Unable to load communication details.');
        })
        .finally(() => {
          if (!signal?.aborted) setLoading(false);
        });
    },
    [grievanceId, token],
  );

  useEffect(() => {
    if (!grievanceId) return;
    setActionError(null);
    setActionSuccess(null);
    setCopied(false);
    const controller = new AbortController();
    loadContext(controller.signal);
    return () => controller.abort();
  }, [grievanceId, loadContext]);

  useEffect(() => {
    if (!grievanceId) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [grievanceId, onClose]);

  if (!grievanceId) return null;

  const activeChannel = ctx?.channels.find((c) => c.channel === selectedChannel) ?? null;

  function applyTemplate(tplId: string) {
    setSelectedTemplateId(tplId);
    const tpl = ctx?.templates.find((t) => t.template_id === tplId);
    if (tpl) {
      setSubject(tpl.subject);
      setMessage(tpl.body);
      setActionError(null);
      setActionSuccess(null);
    }
  }

  async function handleCopy() {
    try {
      await navigator.clipboard.writeText(message);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      setActionError('Unable to copy automatically — please copy the message text manually.');
    }
  }

  async function handleSend(e: React.FormEvent) {
    e.preventDefault();
    if (!grievanceId || !ctx || !activeChannel) return;
    if (message.trim().length < 3) {
      setActionError('Please enter a message before sending.');
      return;
    }
    setSubmitting(true);
    setActionError(null);
    setActionSuccess(null);
    try {
      const res = await sendCaseCommunication(token, grievanceId, {
        channel: selectedChannel,
        template_id: selectedTemplateId,
        subject: selectedChannel === 'email' ? subject.trim() : undefined,
        message: message.trim(),
      });
      if (res.external_url && (selectedChannel === 'whatsapp' || selectedChannel === 'telegram')) {
        window.open(res.external_url, '_blank', 'noopener,noreferrer');
      }
      setActionSuccess(res.message);
      onSent?.();
      // Refresh history to reflect the newly audited entry immediately
      const refreshed = await fetchCaseCommunication(token, grievanceId);
      setCtx(refreshed);
    } catch (err) {
      setActionError(
        err instanceof AdminApiError ? err.message : 'Unable to complete communication action.',
      );
      // Reload history so NOT_CONFIGURED / FAILED attempts show up immediately
      try {
        const refreshed = await fetchCaseCommunication(token, grievanceId);
        setCtx(refreshed);
      } catch {
        // ignore secondary reload error
      }
    } finally {
      setSubmitting(false);
    }
  }

  const emailBlocked =
    selectedChannel === 'email' &&
    (!activeChannel?.available || !ctx?.resend_configured);
  const externalBlocked =
    (selectedChannel === 'whatsapp' || selectedChannel === 'telegram') &&
    !activeChannel?.available;

  return (
    <div
      className="fixed inset-0 z-50 flex justify-end bg-[#17283E]/45 backdrop-blur-[1px]"
      role="dialog"
      aria-modal="true"
      aria-label={`Communicate — ${grievanceId}`}
    >
      <div className="flex h-full w-full max-w-2xl flex-col border-l border-[#E8E4DC] bg-[#F8F7F3] shadow-2xl">
        {/* Header */}
        <div className="flex items-center justify-between border-b border-[#E8E4DC] bg-white px-5 py-4">
          <div className="min-w-0">
            <p className="font-mono text-[10px] font-semibold uppercase tracking-[0.14em] text-[#B38B52]">
              Audited Citizen Communication
            </p>
            <div className="flex flex-wrap items-center gap-2 mt-0.5">
              <h2 className="truncate font-mono text-sm font-bold text-[#17283E]">
                {grievanceId}
              </h2>
              {ctx?.domain_id && (
                <span className="rounded bg-[#17283E]/5 border border-[#17283E]/15 px-1.5 py-0.5 font-mono text-[10px] font-semibold text-[#17283E]">
                  {ctx.domain_id}
                </span>
              )}
              {ctx?.is_sensitive && (
                <span className="inline-flex items-center gap-1 rounded bg-rose-50 border border-rose-200 px-1.5 py-0.5 text-[10px] font-semibold text-rose-800">
                  <Lock className="h-2.5 w-2.5" /> Sensitive
                </span>
              )}
            </div>
            {ctx && (
              <p className="text-[11px] text-[#697586] mt-0.5 truncate">
                Recipient: {ctx.complainant_name || 'Protected / Unavailable'} · Status:{' '}
                {ctx.status_label}
              </p>
            )}
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close communicate drawer"
            className="rounded-lg p-1.5 text-[#697586] hover:bg-[#EAE6DE]/60 hover:text-[#17283E]"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {/* Body */}
        <div className="flex-1 overflow-y-auto px-5 py-4 space-y-4">
          {loading && !ctx ? (
            <div className="space-y-3">
              {[1, 2, 3].map((n) => (
                <div
                  key={n}
                  className="h-20 animate-pulse rounded-xl border border-[#E8E4DC] bg-white"
                />
              ))}
            </div>
          ) : error ? (
            <div className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-xs text-rose-800">
              {error}
            </div>
          ) : ctx ? (
            <>
              {ctx.safety_notice && (
                <div className="flex items-start gap-2.5 rounded-xl border border-amber-300 bg-amber-50 px-3.5 py-2.5 text-xs text-amber-900">
                  <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" />
                  <span>{ctx.safety_notice}</span>
                </div>
              )}

              {/* Channel Selector (only real recipient contacts enabled) */}
              <section className="rounded-xl border border-[#E8E4DC] bg-white p-4 space-y-3">
                <h3 className="font-mono text-[10px] font-semibold uppercase tracking-[0.12em] text-[#697586]">
                  1. Verified Contact Channels
                </h3>
                <div className="grid gap-2.5 sm:grid-cols-3">
                  {ctx.channels.map((ch) => {
                    const Icon = channelIcon(ch.channel);
                    const isSelected = selectedChannel === ch.channel;
                    return (
                      <button
                        key={ch.channel}
                        type="button"
                        onClick={() => {
                          setSelectedChannel(ch.channel);
                          setActionError(null);
                          setActionSuccess(null);
                        }}
                        className={`rounded-xl border p-3 text-left transition ${
                          isSelected
                            ? 'border-[#17283E] bg-[#17283E] text-white shadow-xs'
                            : 'border-[#E8E4DC] bg-[#F8F7F3] text-[#17283E] hover:bg-white'
                        }`}
                      >
                        <div className="flex items-center justify-between gap-1">
                          <span className="inline-flex items-center gap-1.5 text-xs font-semibold">
                            <Icon className="h-3.5 w-3.5" />
                            {ch.label}
                          </span>
                          <span
                            className={`rounded-full px-1.5 py-0.5 text-[9px] font-bold uppercase ${
                              ch.available
                                ? isSelected
                                  ? 'bg-emerald-400/25 text-emerald-100'
                                  : 'bg-emerald-50 text-emerald-800'
                                : isSelected
                                  ? 'bg-white/15 text-white/80'
                                  : 'bg-slate-200 text-slate-600'
                            }`}
                          >
                            {ch.available ? 'Ready' : ch.is_synthetic ? 'Test' : 'N/A'}
                          </span>
                        </div>
                        <p
                          className={`mt-1.5 truncate font-mono text-[10px] ${
                            isSelected ? 'text-white/85' : 'text-[#536170]'
                          }`}
                        >
                          {ch.display_value || 'Not available'}
                        </p>
                      </button>
                    );
                  })}
                </div>

                {activeChannel?.reason_unavailable && (
                  <p className="flex items-start gap-1.5 rounded-lg bg-[#F8F7F3] border border-[#E8E4DC] px-3 py-2 text-[11px] text-[#536170]">
                    <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#B38B52]" />
                    <span>{activeChannel.reason_unavailable}</span>
                  </p>
                )}

                {selectedChannel === 'email' && activeChannel?.available && !ctx.resend_configured && (
                  <p className="rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-[11px] text-amber-900">
                    Backend email delivery (<strong>Resend</strong>) is not configured yet. Set{' '}
                    <code className="font-mono">RESEND_API_KEY</code> and{' '}
                    <code className="font-mono">RESEND_FROM_EMAIL</code> in backend{' '}
                    <code className="font-mono">.env</code> to enable live sending.
                  </p>
                )}
              </section>

              {/* Editable Template & Message Composer */}
              <form
                onSubmit={handleSend}
                className="rounded-xl border border-[#E8E4DC] bg-white p-4 space-y-3"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h3 className="font-mono text-[10px] font-semibold uppercase tracking-[0.12em] text-[#697586]">
                    2. Compose Message
                  </h3>
                  <button
                    type="button"
                    onClick={() => void handleCopy()}
                    className="inline-flex items-center gap-1 rounded-lg border border-[#E8E4DC] bg-[#F8F7F3] px-2.5 py-1 text-[11px] font-medium text-[#17283E] hover:bg-[#EAE6DE]/50"
                  >
                    {copied ? <Check className="h-3 w-3 text-emerald-700" /> : <Copy className="h-3 w-3" />}
                    {copied ? 'Copied' : 'Copy Text'}
                  </button>
                </div>

                {/* Template Pills */}
                <div className="flex flex-wrap gap-1.5">
                  {ctx.templates.map((tpl) => (
                    <button
                      key={tpl.template_id}
                      type="button"
                      onClick={() => applyTemplate(tpl.template_id)}
                      className={`rounded-full border px-2.5 py-1 text-[11px] font-medium transition ${
                        selectedTemplateId === tpl.template_id
                          ? 'border-[#B38B52] bg-[#FBF5EA] text-[#7A5B2B]'
                          : 'border-[#E8E4DC] bg-white text-[#536170] hover:bg-[#F8F7F3]'
                      }`}
                    >
                      {tpl.label}
                    </button>
                  ))}
                </div>

                {selectedChannel === 'email' && (
                  <div>
                    <label className="block text-[11px] font-semibold text-[#17283E] mb-1">
                      Subject
                    </label>
                    <input
                      type="text"
                      value={subject}
                      onChange={(e) => setSubject(e.target.value)}
                      maxLength={200}
                      className="w-full rounded-lg border border-[#E8E4DC] bg-[#F8F7F3] px-3 py-2 text-xs text-[#17283E] focus:border-[#17283E] focus:bg-white focus:outline-none"
                    />
                  </div>
                )}

                <div>
                  <label className="block text-[11px] font-semibold text-[#17283E] mb-1">
                    Message (editable)
                  </label>
                  <textarea
                    rows={6}
                    value={message}
                    onChange={(e) => setMessage(e.target.value)}
                    maxLength={4000}
                    className="w-full rounded-lg border border-[#E8E4DC] bg-[#F8F7F3] px-3 py-2 text-xs leading-relaxed text-[#17283E] focus:border-[#17283E] focus:bg-white focus:outline-none"
                  />
                </div>

                {(selectedChannel === 'whatsapp' || selectedChannel === 'telegram') &&
                  activeChannel?.available && (
                    <p className="text-[11px] text-[#697586]">
                      Note: Opening {activeChannel.label} logs this action as{' '}
                      <strong className="font-mono text-[10px]">EXTERNAL_APP_OPENED</strong> — it
                      does not automatically confirm message delivery.
                    </p>
                  )}

                {actionError && (
                  <p className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-800">
                    {actionError}
                  </p>
                )}
                {actionSuccess && (
                  <p className="flex items-center gap-1.5 rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs text-emerald-800">
                    <CheckCircle2 className="h-3.5 w-3.5 shrink-0" />
                    {actionSuccess}
                  </p>
                )}

                <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
                  {!ctx.can_send ? (
                    <span className="text-xs text-[#697586]">
                      Read-only role: outbound actions disabled.
                    </span>
                  ) : (
                    <button
                      type="submit"
                      disabled={submitting || emailBlocked || externalBlocked}
                      className="inline-flex items-center gap-1.5 rounded-xl bg-[#17283E] px-4 py-2 text-xs font-semibold text-white hover:bg-[#1F3552] disabled:opacity-50"
                    >
                      {selectedChannel === 'email' ? (
                        <Mail className="h-3.5 w-3.5" />
                      ) : (
                        <ExternalLink className="h-3.5 w-3.5" />
                      )}
                      {submitting
                        ? 'Processing...'
                        : selectedChannel === 'email'
                          ? 'Send Email via Resend'
                          : selectedChannel === 'whatsapp'
                            ? 'Open WhatsApp & Log'
                            : activeChannel?.external_url
                              ? 'Open Telegram & Log'
                              : 'Log Telegram Outreach'}
                    </button>
                  )}
                </div>
              </form>

              {/* Audited Communication History */}
              <section className="rounded-xl border border-[#E8E4DC] bg-white p-4 space-y-3">
                <h3 className="flex items-center gap-1.5 font-mono text-[10px] font-semibold uppercase tracking-[0.12em] text-[#697586]">
                  <History className="h-3.5 w-3.5 text-[#B38B52]" />
                  Audited Communication History ({ctx.history.length})
                </h3>
                {ctx.history.length === 0 ? (
                  <p className="text-xs text-[#697586]">
                    No outbound communications recorded for this grievance yet.
                  </p>
                ) : (
                  <div className="space-y-2">
                    {ctx.history.map((h) => {
                      const badgeCls =
                        DELIVERY_BADGE[h.delivery_status] ||
                        'bg-slate-100 text-slate-700 border-slate-300';
                      return (
                        <div
                          key={h.outbox_id}
                          className="rounded-lg border border-[#EAE6DE] bg-[#F8F7F3] p-3 text-xs space-y-1"
                        >
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <div className="flex items-center gap-1.5">
                              <span className="font-mono text-[10px] font-bold uppercase text-[#17283E]">
                                {h.channel}
                              </span>
                              <span className={`rounded border px-1.5 py-0.5 font-mono text-[9px] font-semibold ${badgeCls}`}>
                                {h.delivery_status}
                              </span>
                            </div>
                            <span className="font-mono text-[10px] text-[#697586]">
                              {fmtDate(h.created_at)}
                            </span>
                          </div>
                          <p className="text-[11px] text-[#536170]">
                            To: <span className="font-mono">{h.recipient_ref}</span>
                            {h.admin_actor ? ` · By: ${h.admin_actor}` : ''}
                          </p>
                          {h.subject && (
                            <p className="text-[11px] font-medium text-[#17283E]">{h.subject}</p>
                          )}
                          {h.body_preview && (
                            <p className="text-[11px] text-[#697586] line-clamp-2">{h.body_preview}</p>
                          )}
                          {h.last_error && (
                            <p className="text-[10px] text-rose-700">Error: {h.last_error}</p>
                          )}
                        </div>
                      );
                    })}
                  </div>
                )}
              </section>
            </>
          ) : null}
        </div>
      </div>
    </div>
  );
};
