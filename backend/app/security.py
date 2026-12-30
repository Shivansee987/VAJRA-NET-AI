import logging
import secrets
from collections import deque
from threading import Lock
from time import monotonic

from fastapi import Depends, Header, HTTPException, Request

from app.config import get_settings


import hashlib
import logging
import secrets
from collections import deque
from dataclasses import dataclass
from threading import Lock
from time import monotonic

from fastapi import Depends, Header, HTTPException, Request

from app.config import get_settings


@dataclass(frozen=True)
class CuratorIdentity:
    subject: str
    role: str
    auth_method: str
    mfa_verified: bool = False


def authenticate_curator_token(
    request: Request,
    authorization: str | None,
) -> CuratorIdentity:
    settings = get_settings()
    if settings.auth_mode == "oidc_jwt":
        # Placeholder hook for external OIDC/JWT validation (PyJWT + JWKS) without custom passwords.
        if not settings.oidc_issuer or not settings.oidc_jwks_url:
            raise HTTPException(
                status_code=503,
                detail="OIDC authentication is selected but OIDC_ISSUER/OIDC_JWKS_URL are not configured.",
            )
        raise HTTPException(
            status_code=501,
            detail="OIDC JWKS verification requires an external IdP JWKS integration library.",
        )

    expected = settings.curator_api_key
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
    return CuratorIdentity(subject="curator", role="curator", auth_method="shared_key")


def require_curator(
    request: Request,
    authorization: str | None = Header(default=None),
) -> str:
    return authenticate_curator_token(request, authorization).subject


Curator = Depends(require_curator)

_rate_lock = Lock()
_rate_windows: dict[str, deque[float]] = {}
_redis_client = None
_redis_init_failed = False
logger = logging.getLogger(__name__)


def _get_redis_client():
    global _redis_client, _redis_init_failed
    settings = get_settings()
    if not settings.redis_url or _redis_init_failed:
        return None
    if _redis_client is not None:
        return _redis_client
    try:
        import redis

        _redis_client = redis.Redis.from_url(
            settings.redis_url,
            socket_connect_timeout=1.0,
            socket_timeout=1.0,
            decode_responses=True,
        )
        return _redis_client
    except Exception:
        _redis_init_failed = True
        logger.warning("redis_rate_limit_unavailable falling back to process-local limiter")
        return None


def rate_limit_exceeded(client_id: str, *, now: float, limit: int, window: int) -> int | None:
    redis_client = _get_redis_client()
    if redis_client is not None:
        try:
            key = f"vajra:rl:{client_id}"
            pipe = redis_client.pipeline()
            pipe.incr(key)
            pipe.ttl(key)
            count, ttl = pipe.execute()
            if count == 1 or ttl < 0:
                redis_client.expire(key, window)
                ttl = window
            if int(count) > limit:
                return max(1, int(ttl))
            return None
        except Exception:
            logger.warning("redis_rate_limit_error falling back to process-local limiter")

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


def _rate_limit_client_key(request: Request, settings) -> str:
    ip = request.client.host if request.client else "unknown"
    if settings.trust_proxy_headers:
        forwarded = request.headers.get("x-forwarded-for", "").split(",", 1)[0].strip()
        if forwarded:
            ip = forwarded
    auth = request.headers.get("authorization", "")
    if auth.startswith("Bearer ") and len(auth) > 7:
        token_fp = hashlib.sha256(auth[7:].encode("utf-8")).hexdigest()[:12]
        return f"ip:{ip}:tok:{token_fp}"
    return f"ip:{ip}"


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
        client_id = _rate_limit_client_key(request, settings)
        retry_after = rate_limit_exceeded(
            client_id,
            now=monotonic(),
            limit=settings.rate_limit_requests,
            window=settings.rate_limit_window_seconds,
        )
        if retry_after is not None:
            logger.warning("rate_limit_rejected client=%s path=%s", client_id, path)
            return JSONResponse(
                status_code=429,
                content={"detail": "Request rate limit exceeded. Retry after the indicated interval."},
                headers={"Retry-After": str(retry_after)},
            )
    return await call_next(request)
