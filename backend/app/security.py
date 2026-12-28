import secrets

from fastapi import Depends, Header, HTTPException

from app.config import get_settings


def require_curator(authorization: str | None = Header(default=None)) -> str:
    expected = get_settings().curator_api_key
    if len(expected) < 32:
        raise HTTPException(
            status_code=503,
            detail="Curator actions are disabled. Configure CURATOR_API_KEY with at least 32 characters.",
        )
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="A valid curator Bearer token is required.")
    supplied = authorization[7:]
    if not secrets.compare_digest(supplied, expected):
        raise HTTPException(status_code=401, detail="Invalid curator credentials.")
    return "curator"


Curator = Depends(require_curator)
