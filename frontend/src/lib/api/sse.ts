/**
 * Authenticated Server-Sent Events (SSE) client for live workflow telemetry (F19).
 *
 * Uses fetch + ReadableStream instead of native EventSource so Bearer JWT tokens
 * are sent securely in the Authorization header (never exposed in URL query params).
 */

import { apiClient, NexoraApiError } from "./client";
import type { WorkflowEvent } from "./types";

export interface WorkflowStreamOptions {
  workflowId: string;
  onEvent: (event: WorkflowEvent) => void;
  onError?: (error: Error) => void;
  onClose?: () => void;
  lastEventId?: string | null;
  follow?: boolean;
  signal?: AbortSignal;
}

export async function streamWorkflowEvents(
  options: WorkflowStreamOptions
): Promise<void> {
  const {
    workflowId,
    onEvent,
    onError,
    onClose,
    lastEventId,
    follow = true,
    signal,
  } = options;

  const baseUrl = apiClient.getBaseUrl();
  const token = apiClient.getAccessToken();
  const headers: Record<string, string> = {
    Accept: "text/event-stream",
  };
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }
  if (lastEventId) {
    headers["Last-Event-ID"] = lastEventId;
  }

  const url = `${baseUrl}/api/v1/workflows/${workflowId}/events?follow=${follow ? "true" : "false"}`;

  try {
    const response = await fetch(url, {
      method: "GET",
      headers,
      signal,
    });

    if (!response.ok) {
      throw new NexoraApiError(response.status, {
        detail: `Failed to open workflow event stream (HTTP ${response.status})`,
      });
    }

    if (!response.body) {
      onClose?.();
      return;
    }

    const reader = response.body.getReader();
    const decoder = new TextDecoder("utf-8");
    let buffer = "";

    while (true) {
      const { value, done } = await reader.read();
      if (done) {
        break;
      }

      buffer += decoder.decode(value, { stream: true });
      const blocks = buffer.split("\n\n");
      buffer = blocks.pop() ?? "";

      for (const block of blocks) {
        const lines = block.split("\n");
        const dataLines: string[] = [];

        for (const rawLine of lines) {
          const line = rawLine.trimEnd();
          if (!line || line.startsWith(":")) {
            continue;
          }
          if (line.startsWith("data:")) {
            dataLines.push(line.slice(5).trim());
          }
        }

        if (dataLines.length > 0) {
          const parsed = JSON.parse(dataLines.join("\n")) as WorkflowEvent;
          onEvent(parsed);
        }
      }
    }

    onClose?.();
  } catch (err) {
    if (err instanceof DOMException && err.name === "AbortError") {
      onClose?.();
      return;
    }
    const errorObj = err instanceof Error ? err : new Error(String(err));
    onError?.(errorObj);
  }
}
