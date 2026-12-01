/**
 * Typed HTTP API Client mirroring every route in docs/API_CONTRACT.md (Phase 12 Task P12-2).
 *
 * Enforces:
 * - Automatic Bearer JWT authorization header injection.
 * - Distributed X-Request-ID and X-Trace-Id header correlation.
 * - Typed NexoraApiError wrapping RFC 7807 error envelopes and 429 Retry-After metadata.
 */

import type {
  AccountDetail,
  AccountSummary,
  ApiErrorEnvelope,
  ApprovalApproveRequest,
  ApprovalDecisionResponse,
  ApprovalModifyRequest,
  ApprovalRejectRequest,
  AuthTokenResponse,
  ContactRecord,
  DevOpsPlanApprovalResponse,
  DevOpsTelemetryRequest,
  DevOpsTelemetryResponse,
  ExecutionAuditLogEntry,
  HealthLivenessResponse,
  HealthReadinessResponse,
  HitlApprovalItem,
  InboundEmailRequest,
  InboundEmailResponse,
  KnowledgeDeleteResponse,
  KnowledgeDocumentItem,
  KnowledgeUploadResponse,
  LoginRequest,
  PaginatedResponse,
  RefreshTokenRequest,
  UserProfile,
  WorkflowSessionDetail,
  WorkflowSessionSummary,
} from "./types";

const DEFAULT_API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";

export class NexoraApiError extends Error {
  readonly status: number;
  readonly detail: string;
  readonly errorCode?: string;
  readonly requestId?: string | null;
  readonly traceId?: string | null;
  readonly retryAfter?: number | null;

  constructor(
    status: number,
    envelope: ApiErrorEnvelope,
    retryAfter?: number | null
  ) {
    super(envelope.detail || `API request failed with status ${status}`);
    this.name = "NexoraApiError";
    this.status = status;
    this.detail = envelope.detail;
    this.errorCode = envelope.error_code;
    this.requestId = envelope.request_id;
    this.traceId = envelope.trace_id;
    this.retryAfter = retryAfter ?? null;
  }
}

export interface ApiClientConfig {
  baseUrl?: string;
  getAccessToken?: () => string | null;
}

function createCorrelationId(): string {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return crypto.randomUUID();
  }
  return `req-${Date.now()}-${Math.random().toString(16).slice(2, 10)}`;
}

function buildQuery(params: Record<string, string | number | boolean | undefined | null>): string {
  const sp = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== null && value !== "") {
      sp.set(key, String(value));
    }
  }
  const qs = sp.toString();
  return qs ? `?${qs}` : "";
}

export class NexoraApiClient {
  private readonly baseUrl: string;
  private tokenGetter: () => string | null;

  constructor(config: ApiClientConfig = {}) {
    this.baseUrl = (config.baseUrl ?? DEFAULT_API_BASE_URL).replace(/\/+$/, "");
    this.tokenGetter = config.getAccessToken ?? (() => null);
  }

  setTokenGetter(getter: () => string | null): void {
    this.tokenGetter = getter;
  }

  getBaseUrl(): string {
    return this.baseUrl;
  }

  getAccessToken(): string | null {
    return this.tokenGetter();
  }

  private async request<T>(
    path: string,
    options: {
      method?: "GET" | "POST" | "PUT" | "PATCH" | "DELETE";
      body?: unknown;
      formData?: FormData;
      traceId?: string;
      skipAuth?: boolean;
      signal?: AbortSignal;
    } = {}
  ): Promise<T> {
    const method = options.method ?? "GET";
    const headers: Record<string, string> = {
      "X-Request-ID": createCorrelationId(),
      "X-Trace-Id": options.traceId ?? createCorrelationId(),
    };

    if (!options.skipAuth) {
      const token = this.tokenGetter();
      if (token) {
        headers["Authorization"] = `Bearer ${token}`;
      }
    }

    let requestBody: BodyInit | undefined;
    if (options.formData) {
      requestBody = options.formData;
    } else if (options.body !== undefined) {
      headers["Content-Type"] = "application/json";
      requestBody = JSON.stringify(options.body);
    }

    const response = await fetch(`${this.baseUrl}${path}`, {
      method,
      headers,
      body: requestBody,
      signal: options.signal,
    });

    if (!response.ok) {
      const retryAfterRaw = response.headers.get("Retry-After");
      const retryAfter = retryAfterRaw ? Number.parseInt(retryAfterRaw, 10) : null;
      let envelope: ApiErrorEnvelope;
      try {
        envelope = (await response.json()) as ApiErrorEnvelope;
      } catch {
        envelope = {
          detail: response.statusText || `HTTP ${response.status}`,
          request_id: response.headers.get("X-Request-ID"),
          trace_id: response.headers.get("X-Trace-Id"),
        };
      }
      throw new NexoraApiError(response.status, envelope, retryAfter);
    }

    return (await response.json()) as T;
  }

  // --- Group 1: System & Health ---
  readonly health = {
    live: (signal?: AbortSignal) =>
      this.request<HealthLivenessResponse>("/health", { skipAuth: true, signal }),
    ready: (signal?: AbortSignal) =>
      this.request<HealthReadinessResponse>("/health/ready", { skipAuth: true, signal }),
  };

  // --- Group 2: Identity & Authentication ---
  readonly auth = {
    login: (payload: LoginRequest) =>
      this.request<AuthTokenResponse>("/auth/login", {
        method: "POST",
        body: payload,
        skipAuth: true,
      }),
    refresh: (payload: RefreshTokenRequest) =>
      this.request<AuthTokenResponse>("/auth/refresh", {
        method: "POST",
        body: payload,
        skipAuth: true,
      }),
    me: (signal?: AbortSignal) =>
      this.request<UserProfile>("/auth/me", { signal }),
  };

  // --- Group 3: Inbound Webhooks & Workflow Orchestration ---
  readonly inbound = {
    submitEmail: (payload: InboundEmailRequest, traceId?: string) =>
      this.request<InboundEmailResponse>("/api/v1/inbound/email", {
        method: "POST",
        body: payload,
        traceId,
        skipAuth: true,
      }),
  };

  readonly workflows = {
    list: (
      params: { page?: number; size?: number; status?: string } = {},
      signal?: AbortSignal
    ) =>
      this.request<PaginatedResponse<WorkflowSessionSummary>>(
        `/api/v1/workflows${buildQuery(params)}`,
        { signal }
      ),
    get: (workflowId: string, signal?: AbortSignal) =>
      this.request<WorkflowSessionDetail>(`/api/v1/workflows/${workflowId}`, {
        signal,
      }),
  };

  // --- Group 4: Human-In-The-Loop (HITL) Governance & Approvals ---
  readonly approvals = {
    list: (
      params: { page?: number; size?: number; status?: string } = {},
      signal?: AbortSignal
    ) =>
      this.request<PaginatedResponse<HitlApprovalItem>>(
        `/api/v1/approvals${buildQuery(params)}`,
        { signal }
      ),
    get: (approvalId: string, signal?: AbortSignal) =>
      this.request<HitlApprovalItem>(`/api/v1/approvals/${approvalId}`, {
        signal,
      }),
    approve: (approvalId: string, payload: ApprovalApproveRequest = {}) =>
      this.request<ApprovalDecisionResponse>(
        `/api/v1/approvals/${approvalId}/approve`,
        { method: "POST", body: payload }
      ),
    reject: (approvalId: string, payload: ApprovalRejectRequest) =>
      this.request<ApprovalDecisionResponse>(
        `/api/v1/approvals/${approvalId}/reject`,
        { method: "POST", body: payload }
      ),
    modify: (approvalId: string, payload: ApprovalModifyRequest) =>
      this.request<ApprovalDecisionResponse>(
        `/api/v1/approvals/${approvalId}/modify`,
        { method: "POST", body: payload }
      ),
  };

  // --- Group 5: Accounts & Contacts (CRM Dossiers) ---
  readonly accounts = {
    list: (
      params: { page?: number; size?: number; tier?: string; search?: string } = {},
      signal?: AbortSignal
    ) =>
      this.request<PaginatedResponse<AccountSummary>>(
        `/api/v1/accounts${buildQuery(params)}`,
        { signal }
      ),
    get: (accountId: string, signal?: AbortSignal) =>
      this.request<AccountDetail>(`/api/v1/accounts/${accountId}`, { signal }),
    listContacts: (accountId: string, signal?: AbortSignal) =>
      this.request<ContactRecord[]>(`/api/v1/accounts/${accountId}/contacts`, {
        signal,
      }),
  };

  readonly contacts = {
    list: (
      params: { page?: number; size?: number; search?: string } = {},
      signal?: AbortSignal
    ) =>
      this.request<PaginatedResponse<ContactRecord>>(
        `/api/v1/contacts${buildQuery(params)}`,
        { signal }
      ),
    get: (contactId: string, signal?: AbortSignal) =>
      this.request<ContactRecord>(`/api/v1/contacts/${contactId}`, { signal }),
  };

  // --- Group 6: Knowledge Base & RAG Ingest ---
  readonly knowledge = {
    upload: (file: File, docId: string, title: string) => {
      const formData = new FormData();
      formData.append("file", file);
      formData.append("doc_id", docId);
      formData.append("title", title);
      return this.request<KnowledgeUploadResponse>("/api/v1/knowledge/upload", {
        method: "POST",
        formData,
      });
    },
    list: (
      params: { page?: number; size?: number; search?: string } = {},
      signal?: AbortSignal
    ) =>
      this.request<PaginatedResponse<KnowledgeDocumentItem>>(
        `/api/v1/knowledge${buildQuery(params)}`,
        { signal }
      ),
    delete: (documentId: string) =>
      this.request<KnowledgeDeleteResponse>(`/api/v1/knowledge/${documentId}`, {
        method: "DELETE",
      }),
  };

  // --- Group 7: DevOps & Autonomous Deployment Guardrails ---
  readonly devops = {
    ingestTelemetry: (payload: DevOpsTelemetryRequest) =>
      this.request<DevOpsTelemetryResponse>("/api/v1/devops/telemetry", {
        method: "POST",
        body: payload,
      }),
    approvePlan: (planId: string) =>
      this.request<DevOpsPlanApprovalResponse>(
        `/api/v1/devops/plans/${planId}/approve`,
        { method: "POST" }
      ),
  };

  // --- Group 8: Audit Logging & Observability ---
  readonly audit = {
    listLogs: (
      params: {
        trace_id?: string;
        task_id?: string;
        actor?: string;
        skip?: number;
        limit?: number;
      } = {},
      signal?: AbortSignal
    ) =>
      this.request<PaginatedResponse<ExecutionAuditLogEntry>>(
        `/api/v1/audit/logs${buildQuery(params)}`,
        { signal }
      ),
  };
}

export const apiClient = new NexoraApiClient();
