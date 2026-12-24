import type {
  AdminAnalytics,
  AdminCaseDetail,
  AdminFilterOptions,
  AdminKpis,
  AdminLoginResponse,
  AdminPrincipal,
  AdminQueueQueryParams,
  AdminQueueResponse,
  AdminTriageActionPayload,
  AdminTriageActionResponse,
} from "./adminTypes";

const ADMIN_BACKEND_BASE =
  process.env.NEXT_PUBLIC_CIPHER_BACKEND_BASE?.replace(/\/$/, "") ||
  "http://127.0.0.1:8443";

export class AdminApiError extends Error {
  status: number;
  detail: unknown;

  constructor(message: string, status: number, detail: unknown) {
    super(message);
    this.name = "AdminApiError";
    this.status = status;
    this.detail = detail;
  }
}

async function adminFetch<T>(
  path: string,
  token: string,
  options: RequestInit = {}
): Promise<T> {
  const headers: Record<string, string> = {
    Authorization: `Bearer ${token}`,
    ...(options.headers as Record<string, string> | undefined),
  };
  if (options.body && !headers["Content-Type"]) {
    headers["Content-Type"] = "application/json";
  }

  const res = await fetch(`${ADMIN_BACKEND_BASE}${path}`, {
    ...options,
    headers,
    cache: "no-store",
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
    const message =
      typeof detail === "string"
        ? detail
        : `Backend request failed (HTTP ${res.status})`;
    throw new AdminApiError(message, res.status, detail);
  }
  return parsed as T;
}

export function getAdminBackendBase(): string {
  return ADMIN_BACKEND_BASE;
}

export async function loginAdmin(payload: {
  email: string;
  password: string;
  expected_domain?: string;
}): Promise<AdminLoginResponse> {
  const res = await fetch(`${ADMIN_BACKEND_BASE}/api/v1/admin/auth/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
    cache: "no-store",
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
    const message =
      typeof detail === "string"
        ? detail
        : `Sign-in failed (HTTP ${res.status})`;
    throw new AdminApiError(message, res.status, detail);
  }
  return parsed as AdminLoginResponse;
}

export async function refreshAdminSession(
  refreshToken: string
): Promise<AdminLoginResponse> {
  const res = await fetch(`${ADMIN_BACKEND_BASE}/api/v1/admin/auth/refresh`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ refresh_token: refreshToken }),
    cache: "no-store",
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
    const message =
      typeof detail === "string"
        ? detail
        : `Session refresh failed (HTTP ${res.status})`;
    throw new AdminApiError(message, res.status, detail);
  }
  return parsed as AdminLoginResponse;
}

export function fetchAdminMe(
  token: string,
  signal?: AbortSignal
): Promise<AdminPrincipal> {
  return adminFetch<AdminPrincipal>("/api/v1/admin/me", token, { signal });
}

export function fetchAdminFilterOptions(
  token: string,
  signal?: AbortSignal
): Promise<AdminFilterOptions> {
  return adminFetch<AdminFilterOptions>("/api/v1/admin/filter-options", token, {
    signal,
  });
}

export function fetchAdminKpis(
  token: string,
  params: { domain?: string; period_days?: number } = {},
  signal?: AbortSignal
): Promise<AdminKpis> {
  const qs = new URLSearchParams();
  if (params.domain) qs.set("domain", params.domain);
  if (params.period_days) qs.set("period_days", String(params.period_days));
  const suffix = qs.toString() ? `?${qs.toString()}` : "";
  return adminFetch<AdminKpis>(`/api/v1/admin/kpis${suffix}`, token, {
    signal,
  });
}

export function fetchAdminQueue(
  token: string,
  params: AdminQueueQueryParams = {},
  signal?: AbortSignal
): Promise<AdminQueueResponse> {
  const qs = new URLSearchParams();
  if (params.search) qs.set("search", params.search);
  if (params.domain) qs.set("domain", params.domain);
  if (params.subcategory) qs.set("subcategory", params.subcategory);
  if (params.status) qs.set("status", params.status);
  if (params.channel) qs.set("channel", params.channel);
  if (params.sla_status) qs.set("sla_status", params.sla_status);
  if (params.human_review_only) qs.set("human_review_only", "true");
  if (params.unassigned_only) qs.set("unassigned_only", "true");
  if (params.emergency_only) qs.set("emergency_only", "true");
  if (params.sensitivity_only) qs.set("sensitivity_only", "true");
  if (params.grouped_only) qs.set("grouped_only", "true");
  if (params.sort_by) qs.set("sort_by", params.sort_by);
  if (params.sort_dir) qs.set("sort_dir", params.sort_dir);
  if (params.page) qs.set("page", String(params.page));
  if (params.page_size) qs.set("page_size", String(params.page_size));
  const suffix = qs.toString() ? `?${qs.toString()}` : "";
  return adminFetch<AdminQueueResponse>(`/api/v1/admin/queue${suffix}`, token, {
    signal,
  });
}

export function fetchAdminAnalytics(
  token: string,
  params: { domain?: string } = {},
  signal?: AbortSignal
): Promise<AdminAnalytics> {
  const qs = new URLSearchParams();
  if (params.domain) qs.set("domain", params.domain);
  const suffix = qs.toString() ? `?${qs.toString()}` : "";
  return adminFetch<AdminAnalytics>(`/api/v1/admin/analytics${suffix}`, token, {
    signal,
  });
}

export function fetchAdminCaseDetail(
  token: string,
  grievanceId: string,
  signal?: AbortSignal
): Promise<AdminCaseDetail> {
  return adminFetch<AdminCaseDetail>(
    `/api/v1/admin/cases/${encodeURIComponent(grievanceId)}`,
    token,
    { signal }
  );
}

export function executeAdminTriageAction(
  token: string,
  grievanceId: string,
  payload: AdminTriageActionPayload
): Promise<AdminTriageActionResponse> {
  return adminFetch<AdminTriageActionResponse>(
    `/api/v1/admin/cases/${encodeURIComponent(grievanceId)}/triage`,
    token,
    {
      method: "POST",
      body: JSON.stringify(payload),
    }
  );
}
