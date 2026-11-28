"""Comprehensive unit tests for JSON structured logging and PII masking."""

import json
import logging

from backend.app.core.logging import (
    JSONFormatter,
    get_logger,
    get_request_id,
    get_trace_id,
    mask_pii,
    set_request_id,
    set_trace_id,
    setup_logging,
)


def test_pii_masking_emails_and_phones():
    """Verify personal emails and phone numbers are masked in strings, dicts, and lists."""
    text = "Inquiry from vp_eng@acme.com with phone +1-555-867-5309 requesting info."
    masked = mask_pii(text)

    assert "vp_eng@acme.com" not in masked
    assert "[EMAIL_MASKED]" in masked
    assert "+1-555-867-5309" not in masked
    assert "[PHONE_MASKED]" in masked

    # Dict and List structures
    nested = {
        "email": "lead@company.org",
        "contacts": ["contact@domain.com", "+1 800 555 0199"],
        "count": 42,
    }
    masked_nested = mask_pii(nested)
    assert masked_nested["email"] == "[EMAIL_MASKED]"
    assert masked_nested["contacts"][0] == "[EMAIL_MASKED]"
    assert masked_nested["contacts"][1] == "[PHONE_MASKED]"
    assert masked_nested["count"] == 42


def test_json_formatter_structure():
    """Verify JSONFormatter generates valid JSON with standard fields."""
    formatter = JSONFormatter()
    record = logging.LogRecord(
        name="test_logger",
        level=logging.INFO,
        pathname=__file__,
        lineno=25,
        msg="Inbound enterprise inquiry processed for acme-corp",
        args=(),
        exc_info=None,
    )

    set_trace_id("trace-abc-123")
    set_request_id("req-xyz-789")

    formatted_str = formatter.format(record)
    log_dict = json.loads(formatted_str)

    assert log_dict["level"] == "INFO"
    assert log_dict["logger"] == "test_logger"
    assert log_dict["message"] == "Inbound enterprise inquiry processed for acme-corp"
    assert log_dict["trace_id"] == "trace-abc-123"
    assert log_dict["request_id"] == "req-xyz-789"
    assert "timestamp" in log_dict

    # Clean up contextvars
    set_trace_id(None)
    set_request_id(None)
    assert get_trace_id() is None
    assert get_request_id() is None


def test_json_formatter_pii_scrubbing():
    """Verify JSONFormatter scrubs PII automatically from message content and extra fields."""
    formatter = JSONFormatter()
    record = logging.LogRecord(
        name="test_logger",
        level=logging.WARNING,
        pathname=__file__,
        lineno=50,
        msg="Contacted sales lead john.doe@example.com at 555-123-4567",
        args=(),
        exc_info=None,
    )
    record.extra = {"lead_email": "direct@example.com"}

    formatted_str = formatter.format(record)
    log_dict = json.loads(formatted_str)

    assert "john.doe@example.com" not in log_dict["message"]
    assert "[EMAIL_MASKED]" in log_dict["message"]
    assert "555-123-4567" not in log_dict["message"]
    assert "[PHONE_MASKED]" in log_dict["message"]
    assert log_dict["lead_email"] == "[EMAIL_MASKED]"


def test_json_formatter_exception_formatting():
    """Verify JSONFormatter captures traceback when exception info is present."""
    formatter = JSONFormatter()
    try:
        raise ValueError("Simulated operational failure")
    except ValueError:
        import sys

        record = logging.LogRecord(
            name="test_logger",
            level=logging.ERROR,
            pathname=__file__,
            lineno=80,
            msg="Database query error",
            args=(),
            exc_info=sys.exc_info(),
        )
        formatted_str = formatter.format(record)
        log_dict = json.loads(formatted_str)
        assert "exception" in log_dict
        assert "Simulated operational failure" in log_dict["exception"]


def test_setup_logging_and_get_logger():
    """Verify setup_logging configures root logger and get_logger returns logger."""
    setup_logging(level="DEBUG")
    root_logger = logging.getLogger()
    assert root_logger.level == logging.DEBUG
    assert any(isinstance(h.formatter, JSONFormatter) for h in root_logger.handlers)

    logger = get_logger("techops.core")
    assert logger.name == "techops.core"
