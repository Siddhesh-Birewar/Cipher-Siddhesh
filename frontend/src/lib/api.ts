import type {
  CitizenAuthResponse,
  CitizenProfile,
  PortalDraftSession,
  ProcessingMode,
  ProcessingModesStatus,
  RegistrationResponse,
  VoiceTranscriptionResponse,
} from "./types";

const API_BASE =
  process.env.NEXT_PUBLIC_CIPHER_API_BASE?.replace(/\/$/, "") ||
  "http://127.0.0.1:5678/webhook";

export class ApiError extends Error {
  status: number;
  detail: unknown;
  constructor(message: string, status: number, detail: unknown) {
    super(message);
    this.status = status;
    this.detail = detail;
  }
}

async function apiRequest<T>(
  path: string,
  options: RequestInit & { token?: string | null } = {}
): Promise<T> {
  const { token, headers, ...rest } = options;
  const finalHeaders: Record<string, string> = {
    ...(headers as Record<string, string> | undefined),
  };
  if (token) {
    finalHeaders["Authorization"] = `Bearer ${token}`;
  }
  if (!(rest.body instanceof FormData) && !finalHeaders["Content-Type"]) {
    finalHeaders["Content-Type"] = "application/json";
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...rest,
    headers: finalHeaders,
  });

  const text = await res.text();
  let parsed: unknown = null;
  try {
    parsed = text ? JSON.parse(text) : null;
  } catch {
    parsed = text;
  }

  if (!res.ok) {
    const detail = (parsed as { detail?: unknown } | null)?.detail ?? parsed;
    const msg =
      typeof detail === "string"
        ? detail
        : typeof detail === "object" && detail !== null && "error" in detail
        ? String((detail as { error: unknown }).error)
        : `HTTP ${res.status}`;
    throw new ApiError(msg, res.status, detail);
  }
  return parsed as T;
}

export function authenticateCitizenSession(payload: {
  full_name: string | null;
  email: string;
  email_verified: boolean;
  preferred_language: string;
}): Promise<CitizenAuthResponse> {
  return apiRequest("/api/v1/citizen/auth/session", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function getCitizenProfile(token: string): Promise<CitizenProfile> {
  return apiRequest("/api/v1/citizen/profile", { token });
}

export function updateCitizenProfile(
  token: string,
  payload: { full_name: string; preferred_language?: string }
): Promise<CitizenProfile> {
  return apiRequest("/api/v1/citizen/profile", {
    method: "PATCH",
    token,
    body: JSON.stringify(payload),
  });
}

export function getProcessingModesStatus(): Promise<ProcessingModesStatus> {
  return apiRequest("/api/v1/citizen/modes/status");
}

export function createIntakeSession(
  token: string,
  payload: {
    processing_mode: ProcessingMode;
    online_consent_given: boolean;
    preferred_language: string;
  }
): Promise<PortalDraftSession> {
  return apiRequest("/api/v1/intake/sessions", {
    method: "POST",
    token,
    body: JSON.stringify(payload),
  });
}

export function getIntakeSession(
  token: string,
  conversationId: string
): Promise<PortalDraftSession> {
  return apiRequest(`/api/v1/intake/sessions/${conversationId}`, { token });
}

export function switchSessionMode(
  token: string,
  conversationId: string,
  payload: { processing_mode: ProcessingMode; online_consent_given: boolean }
): Promise<PortalDraftSession> {
  return apiRequest(`/api/v1/intake/sessions/${conversationId}/mode`, {
    method: "POST",
    token,
    body: JSON.stringify(payload),
  });
}

export function updateSessionLanguage(
  token: string,
  conversationId: string,
  preferredLanguage: string
): Promise<PortalDraftSession> {
  return apiRequest(`/api/v1/intake/sessions/${conversationId}/language`, {
    method: "PATCH",
    token,
    body: JSON.stringify({ preferred_language: preferredLanguage }),
  });
}

export function sendIntakeMessage(
  token: string,
  conversationId: string,
  payload: {
    message_text: string;
    idempotency_key?: string;
    input_type?: "text" | "voice";
    raw_transcript?: string;
    corrected_transcript?: string;
    transcription_language?: string;
    transcription_provider?: string;
    stt_request_id?: string;
    audio_evidence_id?: string;
  }
): Promise<PortalDraftSession> {
  return apiRequest(`/api/v1/intake/sessions/${conversationId}/messages`, {
    method: "POST",
    token,
    body: JSON.stringify(payload),
  });
}

export function transcribeVoice(
  token: string,
  conversationId: string,
  audioBlob: Blob,
  filename = "voice.webm"
): Promise<VoiceTranscriptionResponse> {
  const form = new FormData();
  form.append("audio", audioBlob, filename);
  return apiRequest(`/api/v1/intake/sessions/${conversationId}/voice/transcribe`, {
    method: "POST",
    token,
    body: form,
  });
}

export function uploadEvidenceFile(
  token: string,
  conversationId: string,
  file: File
): Promise<PortalDraftSession> {
  const form = new FormData();
  form.append("file", file);
  return apiRequest(`/api/v1/intake/sessions/${conversationId}/evidence`, {
    method: "POST",
    token,
    body: form,
  });
}

export function removeEvidenceFile(
  token: string,
  conversationId: string,
  evidenceId: string
): Promise<PortalDraftSession> {
  return apiRequest(`/api/v1/intake/sessions/${conversationId}/evidence/${evidenceId}`, {
    method: "DELETE",
    token,
  });
}

export function editDraftField(
  token: string,
  conversationId: string,
  fieldKey: string,
  value: string | null
): Promise<PortalDraftSession> {
  return apiRequest(`/api/v1/intake/sessions/${conversationId}/fields`, {
    method: "PATCH",
    token,
    body: JSON.stringify({ field_key: fieldKey, value }),
  });
}

export function confirmAndRegister(
  token: string,
  conversationId: string
): Promise<RegistrationResponse> {
  return apiRequest(`/api/v1/intake/sessions/${conversationId}/register`, {
    method: "POST",
    token,
    body: JSON.stringify({ confirmed: true }),
  });
}
