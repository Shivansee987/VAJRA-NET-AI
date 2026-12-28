from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.analysis_routes import router as analysis_router
from app.config import get_settings
from app.database import initialize_database
from app.models import ReferenceChunk, ReferenceVersion, VerificationReport  # noqa: F401 - registers model metadata
from app.news_routes import router as news_router
from app.reference_routes import router as reference_router
from app.routes import router
from app.security import rate_limit_middleware


@asynccontextmanager
async def lifespan(_: FastAPI):
    if get_settings().auto_create_schema:
        initialize_database()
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
app.include_router(router, prefix="/api")
app.include_router(reference_router, prefix="/api")
app.include_router(analysis_router, prefix="/api")
app.include_router(news_router, prefix="/api")
