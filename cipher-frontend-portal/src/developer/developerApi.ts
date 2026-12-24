import type {
  DeveloperHealthResponse,
  DeveloperSession,
  ExecutionArtifactsResponse,
  ExecutionEvent,
  ExecutionListResponse,
  ExecutionRunDetail,
} from './developerTypes';

export class DeveloperApiError extends Error {
  status: number;
  code: string;

  constructor(message: string, status: number, code = 'API_ERROR') {
    super(message);
    this.name = 'DeveloperApiError';
    this.status = status;
    this.code = code;
  }
}

function readCsrfCookie(): string {
  if (typeof document === 'undefined') return '';
  const match = document.cookie
    .split(';')
    .map((c) => c.trim())
    .find((c) => c.startsWith('cipher_dev_csrf='));
  return match ? decodeURIComponent(match.slice('cipher_dev_csrf='.length)) : '';
}

async function parseError(res: Response): Promise<DeveloperApiError> {
  let message = `Request failed (${res.status})`;
  let code = 'API_ERROR';
  try {
    const body = await res.json();
    const detail = body?.detail;
    if (typeof detail === 'string') {
      message = detail;
    } else if (detail && typeof detail === 'object') {
      if (typeof detail.message === 'string') message = detail.message;
      if (typeof detail.code === 'string') code = detail.code;
    } else if (typeof body?.message === 'string') {
      message = body.message;
    }
  } catch {
    // non-JSON response
  }
  return new DeveloperApiError(message, res.status, code);
}

async function requestJson<T>(path: string, init: RequestInit = {}): Promise<T> {
  const res = await fetch(path, {
    ...init,
    credentials: 'include',
    headers: {
      ...(init.body ? { 'Content-Type': 'application/json' } : {}),
      ...(init.headers || {}),
    },
  });
  if (!res.ok) {
    throw await parseError(res);
  }
  return (await res.json()) as T;
}

export async function loginDeveloper(username: string, password: string): Promise<DeveloperSession> {
  return requestJson<DeveloperSession>('/api/v1/developer/auth/login', {
    method: 'POST',
    body: JSON.stringify({ username, password }),
  });
}

export async function fetchDeveloperSession(): Promise<DeveloperSession> {
  return requestJson<DeveloperSession>('/api/v1/developer/auth/me');
}

export async function logoutDeveloper(csrfToken?: string): Promise<void> {
  const token = csrfToken || readCsrfCookie();
  await requestJson<{ logged_out: boolean }>('/api/v1/developer/auth/logout', {
    method: 'POST',
    headers: token ? { 'X-CSRF-Token': token } : {},
  });
}

export async function fetchDeveloperHealth(): Promise<DeveloperHealthResponse> {
  return requestJson<DeveloperHealthResponse>('/api/v1/developer/health');
}

export interface ExecutionFilters {
  execution_id?: string;
  grievance_id?: string;
  channel?: string;
  domain?: string;
  language?: string;
  provider?: string;
  model?: string;
  status?: string;
  limit?: number;
  offset?: number;
}

export async function fetchExecutions(filters: ExecutionFilters = {}): Promise<ExecutionListResponse> {
  const params = new URLSearchParams();
  Object.entries(filters).forEach(([k, v]) => {
    if (v !== undefined && v !== null && String(v).trim() !== '') {
      params.set(k, String(v).trim());
    }
  });
  const qs = params.toString();
  return requestJson<ExecutionListResponse>(`/api/v1/developer/executions${qs ? `?${qs}` : ''}`);
}

export async function fetchExecutionDetail(lookupId: string): Promise<ExecutionRunDetail> {
  return requestJson<ExecutionRunDetail>(
    `/api/v1/developer/executions/${encodeURIComponent(lookupId)}`,
  );
}

export async function fetchExecutionArtifacts(executionId: string): Promise<ExecutionArtifactsResponse> {
  return requestJson<ExecutionArtifactsResponse>(
    `/api/v1/developer/executions/${encodeURIComponent(executionId)}/artifacts`,
  );
}

export interface StreamCallbacks {
  onOpen?: () => void;
  onEvent: (event: ExecutionEvent) => void;
  onRunStatus?: (status: { execution_id: string; status: string; grievance_id?: string | null }) => void;
  onConnectionChange: (state: 'LIVE' | 'RECONNECTING' | 'DISCONNECTED') => void;
}

export function subscribeExecutionStream(
  executionId: string,
  initialAfterSequence: number,
  callbacks: StreamCallbacks,
): () => void {
  let closed = false;
  let lastSeq = Math.max(0, initialAfterSequence);
  let source: EventSource | null = null;
  let retryTimer: number | null = null;
  let attempts = 0;

  const connect = () => {
    if (closed) return;
    const url = `/api/v1/developer/executions/${encodeURIComponent(executionId)}/stream?after_sequence=${lastSeq}`;
    source = new EventSource(url, { withCredentials: true });

    source.onopen = () => {
      attempts = 0;
      callbacks.onConnectionChange('LIVE');
      callbacks.onOpen?.();
    };

    source.addEventListener('execution_event', (raw) => {
      if (closed) return;
      try {
        const evt = JSON.parse((raw as MessageEvent).data) as ExecutionEvent;
        if (evt.sequence_no > lastSeq) {
          lastSeq = evt.sequence_no;
          callbacks.onEvent(evt);
        }
      } catch {
        // ignore malformed chunk
      }
    });

    source.addEventListener('run_status', (raw) => {
      if (closed) return;
      try {
        const data = JSON.parse((raw as MessageEvent).data);
        callbacks.onRunStatus?.(data);
      } catch {
        // ignore
      }
    });

    source.onerror = () => {
      if (closed) return;
      source?.close();
      source = null;
      attempts += 1;
      if (attempts > 8) {
        callbacks.onConnectionChange('DISCONNECTED');
        return;
      }
      callbacks.onConnectionChange('RECONNECTING');
      const delayMs = Math.min(1000 * Math.pow(1.6, attempts), 15000);
      retryTimer = window.setTimeout(connect, delayMs);
    };
  };

  connect();

  return () => {
    closed = true;
    if (retryTimer !== null) window.clearTimeout(retryTimer);
    source?.close();
    source = null;
  };
}
