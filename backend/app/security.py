import logging
import secrets
from collections import deque
from threading import Lock
from time import monotonic

from fastapi import Depends, Header, HTTPException, Request

from app.config import get_settings


def require_curator(
    request: Request,
    authorization: str | None = Header(default=None),
) -> str:
    expected = get_settings().curator_api_key
    if len(expected) < 32:
        logger.error(
            "curator_actions_disabled ip=%s path=%s",
            request.client.host if request.client else "unknown",
            request.url.path,
        )
        raise HTTPException(
            status_code=503,
            detail="Curator actions are disabled. Configure CURATOR_API_KEY with at least 32 characters.",
        )
    if not authorization or not authorization.startswith("Bearer "):
        logger.warning(
            "curator_auth_rejected reason=missing ip=%s path=%s",
            request.client.host if request.client else "unknown",
            request.url.path,
        )
        raise HTTPException(status_code=401, detail="A valid curator Bearer token is required.")
    supplied = authorization[7:]
    if not secrets.compare_digest(supplied, expected):
        logger.warning(
            "curator_auth_rejected reason=invalid ip=%s path=%s",
            request.client.host if request.client else "unknown",
            request.url.path,
        )
        raise HTTPException(status_code=401, detail="Invalid curator credentials.")
    return "curator"


Curator = Depends(require_curator)

_rate_lock = Lock()
_rate_windows: dict[str, deque[float]] = {}
logger = logging.getLogger(__name__)


def rate_limit_exceeded(client_id: str, *, now: float, limit: int, window: int) -> int | None:
    with _rate_lock:
        bucket = _rate_windows.setdefault(client_id, deque())
        while bucket and now - bucket[0] >= window:
            bucket.popleft()
        if len(bucket) >= limit:
            return max(1, int(window - (now - bucket[0])))
        bucket.append(now)
        if len(_rate_windows) > 10_000:
            stale = [
                key for key, values in _rate_windows.items()
                if not values or now - values[-1] >= window
            ]
            for key in stale[:2_000]:
                _rate_windows.pop(key, None)
        return None


async def rate_limit_middleware(request: Request, call_next):
    path = request.url.path
    expensive_post = request.method == "POST" and (
        path == "/api/verify/recruitment"
        or path == "/api/website-risk/analyze"
        or path == "/api/news/verify"
        or path == "/api/claims/verify"
        or path.startswith("/api/references/")
        or path == "/api/news/articles"
        or path.startswith("/api/news/feeds/")
        or path.startswith("/api/news/discovery/")
        or path.endswith("/review-request")
    )
    if expensive_post:
        from fastapi.responses import JSONResponse

        settings = get_settings()
        client_id = request.client.host if request.client else "unknown"
        if settings.trust_proxy_headers:
            forwarded = request.headers.get("x-forwarded-for", "").split(",", 1)[0].strip()
            if forwarded:
                client_id = forwarded
        retry_after = rate_limit_exceeded(
            client_id,
            now=monotonic(),
            limit=settings.rate_limit_requests,
            window=settings.rate_limit_window_seconds,
        )
        if retry_after is not None:
            logger.warning("rate_limit_rejected ip=%s path=%s", client_id, path)
            return JSONResponse(
                status_code=429,
                content={"detail": "Request rate limit exceeded. Retry after the indicated interval."},
                headers={"Retry-After": str(retry_after)},
            )
    return await call_next(request)
