"""Observability, node tracing, workflow events writer, and distributed trace propagation (F19).

Proves F19: Expose every node transition, tool call, and timing in the Operations Control Center.
Invariants:
1. Telemetry failure must NEVER break a workflow run (strict try/except insulation).
2. Privacy protections: Never expose raw LLM prompts, chain-of-thought, or raw inbound email bodies.
3. Secret scrubbing and PII masking applied automatically to all captured payloads.
4. Distributed X-Trace-Id propagation across async tasks, headers, and event streams.
"""

import asyncio
import contextlib
import enum
import functools
import json
import time
import uuid
from collections import defaultdict
from collections.abc import AsyncGenerator, Callable, Coroutine, Generator
from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, Field

from backend.app.core.guardrails import scrub_secrets
from backend.app.core.logging import (
    get_logger,
    get_request_id,
    get_trace_id,
    mask_pii,
    set_trace_id,
)
from backend.app.core.redis import get_async_redis_client

logger = get_logger(__name__)

# Keys strictly forbidden in observability payloads to prevent leaking raw prompts or internal reasoning
FORBIDDEN_OBSERVABILITY_KEYS: frozenset[str] = frozenset(
    {
        "raw_prompt",
        "prompt",
        "messages",
        "chain_of_thought",
        "inbound_body",
        "email_body",
        "raw_email",
    }
)

# Keys representing credentials that must be redacted even if they don't match standard secret regexes
SENSITIVE_CREDENTIAL_KEYS: frozenset[str] = frozenset(
    {
        "password",
        "token",
        "secret",
        "api_key",
        "access_token",
        "refresh_token",
    }
)


def sanitize_observability_payload(data: Any) -> Any:
    """Sanitize telemetry payload to enforce privacy and security invariants.

    - Strips internal LLM reasoning, prompts, and raw email inputs.
    - Scrubs API keys, bearer tokens, and credentials via scrub_secrets().
    - Redacts credential fields (api_key, password, token).
    - Masks emails and phone numbers via mask_pii().
    """
    if isinstance(data, dict):
        sanitized: dict[str, Any] = {}
        for k, v in data.items():
            k_lower = str(k).lower().strip()
            if k_lower in FORBIDDEN_OBSERVABILITY_KEYS:
                continue
            if k_lower in SENSITIVE_CREDENTIAL_KEYS:
                if isinstance(v, str):
                    scrubbed = scrub_secrets(v).sanitized_text
                    if "[REDACTED_SECRET:" in scrubbed:
                        sanitized[k] = scrubbed
                    else:
                        sanitized[k] = "[REDACTED_SECRET:credential]"
                else:
                    sanitized[k] = "[REDACTED_SECRET:credential]"
                continue
            sanitized[k] = sanitize_observability_payload(v)
        return sanitized
    elif isinstance(data, list):
        return [sanitize_observability_payload(item) for item in data]
    elif isinstance(data, str):
        # First scrub potential secrets (API keys, private keys, database URLs)
        scrubbed = scrub_secrets(data).sanitized_text
        # Then mask PII (email addresses, phone numbers)
        return mask_pii(scrubbed)
    return data


# --- Distributed Trace Context Propagation ---


def get_current_trace_id() -> str:
    """Retrieve the current trace ID from contextvar or return a fallback UUID."""
    current = get_trace_id()
    if current:
        return current
    return str(uuid.uuid4())


def set_current_trace_id(trace_id: str | None) -> None:
    """Explicitly set the active trace ID in the execution context."""
    set_trace_id(trace_id)


@contextlib.contextmanager
def trace_context(trace_id: str | None = None) -> Generator[str, None, None]:
    """Context manager binding a trace ID to the active async context, restoring on exit."""
    previous = get_trace_id()
    effective = trace_id or str(uuid.uuid4())
    set_trace_id(effective)
    try:
        yield effective
    finally:
        set_trace_id(previous)


def propagate_trace_headers(headers: dict[str, str] | None = None) -> dict[str, str]:
    """Inject X-Trace-Id and X-Request-ID into an outgoing or response headers dict."""
    out_headers = dict(headers or {})
    active_trace = get_trace_id() or get_current_trace_id()
    out_headers["X-Trace-Id"] = active_trace
    active_req = get_request_id()
    if active_req:
        out_headers["X-Request-ID"] = active_req
    return out_headers


def extract_trace_id_from_headers(headers: Any) -> str | None:
    """Extract trace ID case-insensitively from a dictionary or mapping of headers."""
    if not hasattr(headers, "items"):
        return None
    for k, v in headers.items():
        if str(k).lower() == "x-trace-id":
            return str(v)
    return None


# --- Workflow Event Types and Schema ---


class WorkflowEventType(str, enum.Enum):
    """Categorized event types emitted during LangGraph node transitions and tool calls."""

    NODE_START = "node_start"
    NODE_TRANSITION = "node_transition"
    TOOL_CALL = "tool_call"
    HITL_PAUSED = "hitl_paused"
    WORKFLOW_COMPLETE = "workflow_complete"
    NODE_ERROR = "node_error"


class WorkflowEvent(BaseModel):
    """Structured event capturing real-time telemetry across agent workflows (F19)."""

    event_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    event_type: WorkflowEventType
    task_id: str
    workflow_session_id: str | None = None
    trace_id: str | None = None
    node: str | None = None
    agent: str | None = None
    tool: str | None = None
    duration_ms: int | None = None
    payload: dict[str, Any] = Field(default_factory=dict)
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    def to_dict(self) -> dict[str, Any]:
        """Convert event to serializable dictionary."""
        data = self.model_dump(mode="json")
        data["event_type"] = self.event_type.value
        return data

    def to_sse(self) -> str:
        """Format event for Server-Sent Events (SSE) streaming (`GET /api/v1/workflows/{id}/events`)."""
        payload_json = json.dumps(self.to_dict(), default=str)
        return f"event: {self.event_type.value}\ndata: {payload_json}\n\n"


# --- Workflow Events Writer ---


class WorkflowEventWriter:
    """Telemetry writer persisting and broadcasting workflow events via Redis and memory fallback."""

    def __init__(self, key_prefix: str = "workflow_events") -> None:
        self._prefix = key_prefix
        # In-memory history buffer: task_id -> list of WorkflowEvent
        self._memory_history: dict[str, list[WorkflowEvent]] = defaultdict(list)
        # In-memory pub/sub subscribers: task_id -> set of asyncio.Queue
        self._subscribers: dict[str, set[asyncio.Queue[WorkflowEvent]]] = defaultdict(
            set
        )

    async def write_event(self, event: WorkflowEvent) -> None:
        """Record and broadcast an event.

        Strict invariant: Any telemetry failure is caught and logged. Never raises.
        """
        try:
            # 1. Sanitize payload before storage
            event.payload = sanitize_observability_payload(event.payload)

            # 2. Append to in-memory history
            self._memory_history[event.task_id].append(event)

            # 3. Notify in-memory subscribers
            if event.task_id in self._subscribers:
                for q in list(self._subscribers[event.task_id]):
                    try:
                        q.put_nowait(event)
                    except Exception as queue_exc:  # noqa: BLE001
                        logger.debug(
                            "Failed to deliver to subscriber queue",
                            extra={"error": str(queue_exc)},
                        )

            # 4. Write to Redis (list + pubsub)
            try:
                redis_client = await get_async_redis_client()
                if redis_client is not None:
                    event_json = json.dumps(event.to_dict(), default=str)
                    redis_key = f"{self._prefix}:{event.task_id}"
                    channel_key = f"{self._prefix}_channel:{event.task_id}"

                    await redis_client.rpush(redis_key, event_json)
                    # 7-day event retention window
                    await redis_client.expire(redis_key, 86400 * 7)
                    await redis_client.publish(channel_key, event_json)
            except Exception as redis_exc:  # noqa: BLE001
                logger.debug(
                    "Redis event write fallback to memory buffer",
                    extra={"error": str(redis_exc), "task_id": event.task_id},
                )

        except Exception as exc:  # noqa: BLE001
            # Observability telemetry write must NEVER crash a workflow run
            logger.warning(
                "Failed to record workflow event telemetry",
                extra={
                    "error": str(exc),
                    "event_type": getattr(event, "event_type", None),
                    "task_id": getattr(event, "task_id", None),
                },
            )

    async def get_events(self, task_id: str, limit: int = 100) -> list[WorkflowEvent]:
        """Retrieve historical events for a task, querying Redis with memory fallback."""
        try:
            redis_client = await get_async_redis_client()
            if redis_client is not None:
                redis_key = f"{self._prefix}:{task_id}"
                raw_items = await redis_client.lrange(redis_key, -limit, -1)
                if raw_items:
                    events: list[WorkflowEvent] = []
                    for raw in raw_items:
                        data = json.loads(raw)
                        events.append(WorkflowEvent(**data))
                    return events
        except Exception as exc:  # noqa: BLE001
            logger.debug(
                "Redis get_events failed; reading from memory fallback",
                extra={"error": str(exc), "task_id": task_id},
            )

        # Fallback to in-memory history
        history = self._memory_history.get(task_id, [])
        return history[-limit:]

    @contextlib.asynccontextmanager
    async def subscription_queue(
        self, task_id: str
    ) -> AsyncGenerator[asyncio.Queue[WorkflowEvent], None]:
        """Register an in-memory subscriber queue immediately and release it on exit."""
        queue: asyncio.Queue[WorkflowEvent] = asyncio.Queue()
        self._subscribers[task_id].add(queue)
        try:
            yield queue
        finally:
            self._subscribers[task_id].discard(queue)
            if not self._subscribers[task_id]:
                self._subscribers.pop(task_id, None)

    async def subscribe(self, task_id: str) -> AsyncGenerator[WorkflowEvent, None]:
        """Subscribe to real-time events for a workflow task (for SSE event streams)."""
        async with self.subscription_queue(task_id) as queue:
            while True:
                event = await queue.get()
                yield event


# --- Node Span and Node Tracer ---


class NodeSpan:
    """Active execution span inside a LangGraph node recording tools, timings, and transitions."""

    def __init__(
        self,
        node_name: str,
        agent_name: str,
        task_id: str,
        workflow_session_id: str | None,
        trace_id: str,
        event_writer: WorkflowEventWriter,
    ) -> None:
        self.node_name = node_name
        self.agent_name = agent_name
        self.task_id = task_id
        self.workflow_session_id = workflow_session_id
        self.trace_id = trace_id
        self.event_writer = event_writer
        self.start_time: float = time.perf_counter()
        self.output_payload: dict[str, Any] = {}
        self._pending_tasks: list[asyncio.Task[None]] = []

    def record_tool_call(
        self,
        tool: str,
        target: str | None = None,
        result: Any = None,
        payload: dict[str, Any] | None = None,
    ) -> None:
        """Record an external tool invocation (e.g. CRM query, Tavily search, calendar invite)."""
        tool_payload = dict(payload or {})
        if target is not None:
            tool_payload["target"] = target
        if result is not None:
            tool_payload["result"] = result

        event = WorkflowEvent(
            event_type=WorkflowEventType.TOOL_CALL,
            task_id=self.task_id,
            workflow_session_id=self.workflow_session_id,
            trace_id=self.trace_id,
            node=self.node_name,
            agent=self.agent_name,
            tool=tool,
            payload=tool_payload,
        )

        try:
            loop = asyncio.get_running_loop()
            task = loop.create_task(self.event_writer.write_event(event))
            self._pending_tasks.append(task)
        except RuntimeError:
            pass

    async def arecord_tool_call(
        self,
        tool: str,
        target: str | None = None,
        result: Any = None,
        payload: dict[str, Any] | None = None,
    ) -> None:
        """Asynchronously record an external tool invocation and persist immediately."""
        tool_payload = dict(payload or {})
        if target is not None:
            tool_payload["target"] = target
        if result is not None:
            tool_payload["result"] = result

        event = WorkflowEvent(
            event_type=WorkflowEventType.TOOL_CALL,
            task_id=self.task_id,
            workflow_session_id=self.workflow_session_id,
            trace_id=self.trace_id,
            node=self.node_name,
            agent=self.agent_name,
            tool=tool,
            payload=tool_payload,
        )
        await self.event_writer.write_event(event)

    def record_hitl_paused(
        self,
        task_id: str | None = None,
        deal_size: Any = None,
        reason: str | None = None,
        payload: dict[str, Any] | None = None,
    ) -> None:
        """Record a human-in-the-loop pause event."""
        hitl_payload = dict(payload or {})
        if deal_size is not None:
            hitl_payload["deal_size"] = deal_size
        if reason is not None:
            hitl_payload["reason"] = reason

        event = WorkflowEvent(
            event_type=WorkflowEventType.HITL_PAUSED,
            task_id=task_id or self.task_id,
            workflow_session_id=self.workflow_session_id,
            trace_id=self.trace_id,
            node=self.node_name,
            agent=self.agent_name,
            payload=hitl_payload,
        )

        try:
            loop = asyncio.get_running_loop()
            task = loop.create_task(self.event_writer.write_event(event))
            self._pending_tasks.append(task)
        except RuntimeError:
            pass

    async def arecord_hitl_paused(
        self,
        task_id: str | None = None,
        deal_size: Any = None,
        reason: str | None = None,
        payload: dict[str, Any] | None = None,
    ) -> None:
        """Asynchronously record a human-in-the-loop pause event and persist immediately."""
        hitl_payload = dict(payload or {})
        if deal_size is not None:
            hitl_payload["deal_size"] = deal_size
        if reason is not None:
            hitl_payload["reason"] = reason

        event = WorkflowEvent(
            event_type=WorkflowEventType.HITL_PAUSED,
            task_id=task_id or self.task_id,
            workflow_session_id=self.workflow_session_id,
            trace_id=self.trace_id,
            node=self.node_name,
            agent=self.agent_name,
            payload=hitl_payload,
        )
        await self.event_writer.write_event(event)

    def set_output(self, output: dict[str, Any]) -> None:
        """Set the output partial state dictionary for the node transition."""
        self.output_payload = dict(output or {})


class NodeTracer:
    """Orchestrator tracer wrapping LangGraph nodes in structured telemetry spans (F19)."""

    def __init__(self, event_writer: WorkflowEventWriter | None = None) -> None:
        self.event_writer = event_writer or get_event_writer()

    async def _safe_write(self, event: WorkflowEvent) -> None:
        """Safely write telemetry event with defensive try/except insulation."""
        try:
            await self.event_writer.write_event(event)
        except Exception as exc:  # noqa: BLE001
            logger.warning(
                "Telemetry writer raised exception; insulated from node execution",
                extra={"error": str(exc), "event_type": event.event_type},
            )

    async def safe_write(self, event: WorkflowEvent) -> None:
        """Public safe event write with error insulation (F19)."""
        await self._safe_write(event)

    @contextlib.asynccontextmanager
    async def node(
        self,
        node_name: str,
        agent_name: str = "orchestrator",
        task_id: str | None = None,
        workflow_session_id: str | None = None,
    ) -> AsyncGenerator[NodeSpan, None]:
        """Wrap a node execution in an async telemetry span.

        Emits node_start on entry, and node_transition or node_error on exit.
        Telemetry writes are fully insulated: errors never disrupt workflow execution.
        """
        active_trace_id = get_trace_id() or get_current_trace_id()
        effective_task_id = task_id or f"task-{uuid.uuid4().hex[:12]}"

        span = NodeSpan(
            node_name=node_name,
            agent_name=agent_name,
            task_id=effective_task_id,
            workflow_session_id=workflow_session_id,
            trace_id=active_trace_id,
            event_writer=self.event_writer,
        )

        # Emit NODE_START event
        start_event = WorkflowEvent(
            event_type=WorkflowEventType.NODE_START,
            task_id=effective_task_id,
            workflow_session_id=workflow_session_id,
            trace_id=active_trace_id,
            node=node_name,
            agent=agent_name,
        )
        await self._safe_write(start_event)

        error_occurred = False
        try:
            yield span
        except Exception as exc:
            error_occurred = True
            duration_ms = max(0, int((time.perf_counter() - span.start_time) * 1000))

            # Await any pending background tool calls
            if span._pending_tasks:
                await asyncio.gather(*span._pending_tasks, return_exceptions=True)

            # Record error event
            error_event = WorkflowEvent(
                event_type=WorkflowEventType.NODE_ERROR,
                task_id=effective_task_id,
                workflow_session_id=workflow_session_id,
                trace_id=active_trace_id,
                node=node_name,
                agent=agent_name,
                duration_ms=duration_ms,
                payload={
                    "error_type": exc.__class__.__name__,
                    "error_message": str(exc),
                },
            )
            await self._safe_write(error_event)
            raise
        finally:
            if not error_occurred:
                duration_ms = max(
                    0, int((time.perf_counter() - span.start_time) * 1000)
                )

                # Await any pending background tool calls
                if span._pending_tasks:
                    await asyncio.gather(*span._pending_tasks, return_exceptions=True)

                transition_event = WorkflowEvent(
                    event_type=WorkflowEventType.NODE_TRANSITION,
                    task_id=effective_task_id,
                    workflow_session_id=workflow_session_id,
                    trace_id=active_trace_id,
                    node=node_name,
                    agent=agent_name,
                    duration_ms=duration_ms,
                    payload=span.output_payload,
                )
                await self._safe_write(transition_event)

    def trace_node(
        self,
        node_name: str,
        agent_name: str = "orchestrator",
    ) -> Callable[
        [Callable[..., Coroutine[Any, Any, dict[str, Any]]]],
        Callable[..., Coroutine[Any, Any, dict[str, Any]]],
    ]:
        """Decorator wrapping an async LangGraph node function in NodeTracer telemetry."""

        def decorator(
            func: Callable[..., Coroutine[Any, Any, dict[str, Any]]],
        ) -> Callable[..., Coroutine[Any, Any, dict[str, Any]]]:
            @functools.wraps(func)
            async def wrapper(
                state: dict[str, Any], *args: Any, **kwargs: Any
            ) -> dict[str, Any]:
                task_id = state.get("task_id") if isinstance(state, dict) else None
                wf_id = (
                    state.get("workflow_session_id") or state.get("session_id")
                    if isinstance(state, dict)
                    else None
                )

                async with self.node(
                    node_name=node_name,
                    agent_name=agent_name,
                    task_id=str(task_id) if task_id else None,
                    workflow_session_id=str(wf_id) if wf_id else None,
                ) as span:
                    result = await func(state, *args, **kwargs)
                    if isinstance(result, dict):
                        span.set_output(result)
                    return result

            return wrapper

        return decorator


# --- Global Singletons and Factories ---

_global_event_writer: WorkflowEventWriter | None = None
_global_tracer: NodeTracer | None = None


def get_event_writer() -> WorkflowEventWriter:
    """Retrieve or initialize the global WorkflowEventWriter singleton."""
    global _global_event_writer
    if _global_event_writer is None:
        _global_event_writer = WorkflowEventWriter()
    return _global_event_writer


def get_tracer() -> NodeTracer:
    """Retrieve or initialize the global NodeTracer singleton."""
    global _global_tracer
    if _global_tracer is None:
        _global_tracer = NodeTracer(event_writer=get_event_writer())
    return _global_tracer


# Canonical tracer instance for direct import: from backend.app.core.observability import tracer
tracer: NodeTracer = get_tracer()
