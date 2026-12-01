"""JSON structured logging with PII masking and distributed trace context."""

import datetime
import json
import logging
import re
from contextvars import ContextVar
from typing import Any

# Context variables for request tracing
_trace_id_ctx: ContextVar[str | None] = ContextVar("trace_id", default=None)
_request_id_ctx: ContextVar[str | None] = ContextVar("request_id", default=None)

# Regular expressions for PII identification
EMAIL_REGEX = re.compile(r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+")
PHONE_REGEX = re.compile(r"(?:\+?\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}")
UUID_REGEX = re.compile(
    r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$"
)


def set_trace_id(trace_id: str | None) -> None:
    """Set the current trace ID in execution context."""
    _trace_id_ctx.set(trace_id)


def get_trace_id() -> str | None:
    """Get the current trace ID from execution context."""
    return _trace_id_ctx.get()


def set_request_id(request_id: str | None) -> None:
    """Set the current request ID in execution context."""
    _request_id_ctx.set(request_id)


def get_request_id() -> str | None:
    """Get the current request ID from execution context."""
    return _request_id_ctx.get()


def mask_pii(text: Any) -> Any:
    """Mask email addresses and phone numbers in text or dict structures."""
    if isinstance(text, str):
        if UUID_REGEX.fullmatch(text):
            return text
        text = EMAIL_REGEX.sub("[EMAIL_MASKED]", text)
        text = PHONE_REGEX.sub("[PHONE_MASKED]", text)
        return text
    elif isinstance(text, dict):
        return {k: mask_pii(v) for k, v in text.items()}
    elif isinstance(text, list):
        return [mask_pii(item) for item in text]
    return text


class JSONFormatter(logging.Formatter):
    """Custom formatter emitting structured JSON log records with PII masking."""

    def format(self, record: logging.LogRecord) -> str:
        raw_message = record.getMessage()
        masked_message = mask_pii(raw_message)

        log_data: dict[str, Any] = {
            "timestamp": datetime.datetime.fromtimestamp(
                record.created, tz=datetime.timezone.utc
            ).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": masked_message,
            "trace_id": get_trace_id(),
            "request_id": get_request_id(),
            "path": record.pathname,
            "line": record.lineno,
        }

        # Handle exception information if present
        if record.exc_info:
            log_data["exception"] = self.formatException(record.exc_info)

        # Merge custom extra fields if provided
        if hasattr(record, "extra") and isinstance(record.extra, dict):
            for k, v in record.extra.items():
                if k not in log_data:
                    log_data[k] = mask_pii(v)

        return json.dumps(log_data)


def setup_logging(level: str = "INFO") -> None:
    """Initialize structured JSON logging for the application."""
    root_logger = logging.getLogger()
    root_logger.setLevel(level)

    # Avoid adding duplicate handlers if already configured
    if not any(isinstance(h.formatter, JSONFormatter) for h in root_logger.handlers):
        handler = logging.StreamHandler()
        handler.setFormatter(JSONFormatter())
        root_logger.handlers = [handler]


def get_logger(name: str) -> logging.Logger:
    """Get or create a named logger configured with JSON structured formatting."""
    logger = logging.getLogger(name)
    if not logging.getLogger().handlers:
        setup_logging()
    return logger
