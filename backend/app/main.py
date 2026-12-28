from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.database import initialize_database
from app.models import ReferenceChunk, ReferenceVersion, VerificationReport  # noqa: F401 - registers model metadata
from app.reference_routes import router as reference_router
from app.routes import router


@asynccontextmanager
async def lifespan(_: FastAPI):
    initialize_database()
    yield


app = FastAPI(
    title="VAJRA-NET AI API",
    description="Evidence-based recruitment-document verification. A missing reference always means insufficient evidence.",
    version="0.1.0",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().allowed_origins,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", "Authorization"],
)
app.include_router(router, prefix="/api")
app.include_router(reference_router, prefix="/api")
