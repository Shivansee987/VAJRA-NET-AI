from contextlib import asynccontextmanager
from uuid import uuid4

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.analysis_routes import router as analysis_router
from app.config import get_settings
from app.database import initialize_database
from app.models import ReferenceChunk, ReferenceVersion, VerificationReport  # noqa: F401 - registers model metadata
from app.news_routes import router as news_router
from app.observability import configure_logging, metrics, set_request_id
from app.reference_routes import router as reference_router
from app.routes import router
from app.security import rate_limit_middleware


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings = get_settings()
    configure_logging(settings.log_format)
    if settings.auto_create_schema:
        initialize_database()
    if settings.warmup_models_on_startup:
        from app.services.embeddings import _load_sentence_model
        from app.services.ner import _load_ner_pipeline
        from app.services.nli import _load_nli_model

        _load_sentence_model()
        _load_nli_model()
        _load_ner_pipeline()
    yield


app = FastAPI(
    title="VAJRA-NET AI API",
    description="Evidence-based verification with curator-reviewed public sources. Missing evidence is never treated as proof of falsity.",
    version="0.1.0",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().allowed_origins,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", "Authorization"],
)
app.middleware("http")(rate_limit_middleware)


@app.middleware("http")
async def security_and_observability_middleware(request, call_next):
    request_id = (request.headers.get("x-request-id") or str(uuid4()))[:64]
    token = set_request_id(request_id)
    try:
        response = await call_next(request)
    finally:
        from app.observability import _request_id_ctx

        _request_id_ctx.reset(token)
    metrics.record_request(response.status_code)
    response.headers.setdefault("X-Request-ID", request_id)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
    return response


app.include_router(router, prefix="/api")
app.include_router(reference_router, prefix="/api")
app.include_router(analysis_router, prefix="/api")
app.include_router(news_router, prefix="/api")
