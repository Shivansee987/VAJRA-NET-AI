import contextvars
import json
import logging
import re
from datetime import datetime, timezone
from threading import Lock

_request_id_ctx: contextvars.ContextVar[str] = contextvars.ContextVar("request_id", default="-")
_SECRET_REDACTION_RE = re.compile(
    r"(Bearer\s+[A-Za-z0-9._\-~+/=]+|CURATOR_API_KEY=\S+|postgresql\+psycopg://[^@]+@)",
    re.IGNORECASE,
)


def get_request_id() -> str:
    return _request_id_ctx.get()


def set_request_id(value: str):
    return _request_id_ctx.set(value)


def redact_secrets(message: str) -> str:
    return _SECRET_REDACTION_RE.sub("[REDACTED]", message)


class StructuredJsonFormatter(logging.Formatter):
    """Structured JSON log formatter with automatic secret redaction and request ID."""

    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "request_id": get_request_id(),
            "message": redact_secrets(record.getMessage()),
        }
        if record.exc_info:
            payload["exception"] = redact_secrets(self.formatException(record.exc_info))
        return json.dumps(payload, ensure_ascii=False)


def configure_logging(log_format: str = "text") -> None:
    if log_format.casefold() != "json":
        return
    root = logging.getLogger()
    handler = logging.StreamHandler()
    handler.setFormatter(StructuredJsonFormatter())
    root.handlers = [handler]
    if root.level == logging.NOTSET:
        root.setLevel(logging.INFO)


class MetricsCollector:
    """Thread-safe in-process operational counters (non-sensitive aggregates only)."""

    def __init__(self) -> None:
        self._lock = Lock()
        self._requests_total = 0
        self._errors_5xx = 0
        self._rate_limited_total = 0
        self._auth_rejected_total = 0

    def record_request(self, status_code: int) -> None:
        with self._lock:
            self._requests_total += 1
            if status_code >= 500:
                self._errors_5xx += 1
            elif status_code == 429:
                self._rate_limited_total += 1
            elif status_code == 401:
                self._auth_rejected_total += 1

    def snapshot(self) -> dict[str, int]:
        with self._lock:
            return {
                "requests_total": self._requests_total,
                "errors_5xx": self._errors_5xx,
                "rate_limited_total": self._rate_limited_total,
                "auth_rejected_total": self._auth_rejected_total,
            }


metrics = MetricsCollector()
