import type {
  TestExtractedFields,
  TestPortalConfig,
  TestSessionState,
} from "./types";

const BASE = "/api/v1/test/intake";

async function parseOrThrow<T>(res: Response): Promise<T> {
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      if (body?.detail) detail = String(body.detail);
    } catch {
      // ignore non-json error body
    }
    throw new Error(detail);
  }
  return (await res.json()) as T;
}

export async function fetchTestConfig(): Promise<TestPortalConfig> {
  const res = await fetch(`${BASE}/config`, { cache: "no-store" });
  return parseOrThrow<TestPortalConfig>(res);
}

export async function testSarvamConnection(): Promise<{
  llm: Record<string, unknown>;
  stt: Record<string, unknown>;
}> {
  const res = await fetch(`${BASE}/test-sarvam`, { method: "POST" });
  return parseOrThrow(res);
}

export async function createTestSession(
  selectedLanguage: string,
  selectedLanguageCode: string
): Promise<TestSessionState> {
  const res = await fetch(`${BASE}/sessions`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      selected_language: selectedLanguage,
      selected_language_code: selectedLanguageCode,
    }),
  });
  return parseOrThrow<TestSessionState>(res);
}

export async function updateSessionLanguage(
  sessionId: string,
  selectedLanguage: string,
  selectedLanguageCode: string
): Promise<TestSessionState> {
  const res = await fetch(`${BASE}/sessions/${sessionId}/language`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      selected_language: selectedLanguage,
      selected_language_code: selectedLanguageCode,
    }),
  });
  return parseOrThrow<TestSessionState>(res);
}

export async function sendTestMessage(
  sessionId: string,
  text: string,
  source: "typed" | "voice_transcript",
  originalLanguage?: string | null
): Promise<TestSessionState> {
  const res = await fetch(`${BASE}/sessions/${sessionId}/messages`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      text,
      source,
      original_language: originalLanguage || null,
    }),
  });
  return parseOrThrow<TestSessionState>(res);
}

export async function transcribeAudio(
  sessionId: string,
  audioBlob: Blob,
  languageCode: string = "unknown"
): Promise<{
  result: { request_id: string; transcript: string; language_code: string };
  diagnostics: Record<string, unknown>;
}> {
  const form = new FormData();
  form.append("file", audioBlob, "voice-recording.webm");
  form.append("session_id", sessionId);
  form.append("language_code", languageCode);

  const res = await fetch(`${BASE}/transcribe`, {
    method: "POST",
    body: form,
  });
  return parseOrThrow(res);
}

export async function uploadTestAttachment(
  sessionId: string,
  file: File
): Promise<TestSessionState> {
  const form = new FormData();
  form.append("file", file);
  const res = await fetch(`${BASE}/sessions/${sessionId}/attachments`, {
    method: "POST",
    body: form,
  });
  return parseOrThrow<TestSessionState>(res);
}

export async function removeTestAttachment(
  sessionId: string,
  attachmentId: string
): Promise<TestSessionState> {
  const res = await fetch(
    `${BASE}/sessions/${sessionId}/attachments/${attachmentId}`,
    { method: "DELETE" }
  );
  return parseOrThrow<TestSessionState>(res);
}

export async function updateTestFields(
  sessionId: string,
  extractedFields: TestExtractedFields
): Promise<TestSessionState> {
  const res = await fetch(`${BASE}/sessions/${sessionId}/fields`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ extracted_fields: extractedFields }),
  });
  return parseOrThrow<TestSessionState>(res);
}

export async function saveTestDraft(sessionId: string): Promise<TestSessionState> {
  const res = await fetch(`${BASE}/sessions/${sessionId}/save-draft`, {
    method: "POST",
  });
  return parseOrThrow<TestSessionState>(res);
}

export async function resetTestSession(sessionId: string): Promise<void> {
  await fetch(`${BASE}/sessions/${sessionId}`, { method: "DELETE" });
}
