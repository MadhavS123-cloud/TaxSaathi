import os
import sys
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from db.session import engine, Base, SessionLocal
import db.models  # noqa: F401  (register tables before create_all)
from routes.auth import router as auth_router
from routes.clients import router as clients_router
from routes.cases import router as cases_router
from routes.documents import router as documents_router
from routes.reconciliation import router as reconciliation_router
from routes.itc import router as itc_router
from routes.ask_data import router as ask_data_router
from routes.advisory import router as advisory_router
from routes.dashboard import router as dashboard_router
from routes.roi import router as roi_router
from routes.deadlines import router as deadlines_router
from routes.activities import router as activities_router
from routes.review import router as review_router
from routes.extract import router as extract_router
from routes.notice import router as notice_router
from routes.draft import router as draft_router
from routes.communication import router as communication_router
from routes.voice import router as voice_router

logger = logging.getLogger(__name__)

# Env
ENV = os.getenv("ENV", "development").lower()
IS_DEV = ENV == "development"

# JWT guard
_jwt_secret = os.getenv("JWT_SECRET", "")
if not _jwt_secret and not IS_DEV:
    logger.critical("JWT_SECRET is not set. Refusing to start in production.")
    sys.exit(1)
elif not _jwt_secret:
    logger.warning("JWT_SECRET not set — protected routes will return HTTP 500.")

# Docs visibility
_docs_url = "/docs" if IS_DEV else None
_redoc_url = "/redoc" if IS_DEV else None
_openapi_url = "/openapi.json" if IS_DEV else None

# FastAPI app
app = FastAPI(
    title="TaxSaathi API",
    docs_url=_docs_url,
    redoc_url=_redoc_url,
    openapi_url=_openapi_url,
)

# CORS — credentials (cookie auth) require an explicit origin list, never "*".
_DEFAULT_PROD_ORIGINS = [
    "https://tax-saathi-gamma.vercel.app",
    "http://139.84.218.33",
]
_DEFAULT_DEV_ORIGINS = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:3000",
    "http://127.0.0.1:3000",
]

_env_origins_raw = os.getenv("CORS_ALLOWED_ORIGINS", "")
_extra_origins = [o.strip() for o in _env_origins_raw.split(",") if o.strip()]

allowed_origins = list(dict.fromkeys(_DEFAULT_PROD_ORIGINS + _DEFAULT_DEV_ORIGINS + _extra_origins))

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount all routers
app.include_router(auth_router)
app.include_router(clients_router)
app.include_router(cases_router)
app.include_router(documents_router)
app.include_router(reconciliation_router)
app.include_router(itc_router)
app.include_router(ask_data_router)
app.include_router(advisory_router)
app.include_router(dashboard_router)
app.include_router(roi_router)
app.include_router(deadlines_router)
app.include_router(activities_router)
app.include_router(review_router)
app.include_router(extract_router)
app.include_router(notice_router)
app.include_router(draft_router)
app.include_router(communication_router)
app.include_router(voice_router)

# Create any missing table. Alembic upgrades additive changes and records
# the schema version; run `alembic upgrade head` as well.
Base.metadata.create_all(bind=engine)
logger.info("Database schema is ready (%s).", engine.dialect.name)

# Ensure upload directory exists
_this_dir = os.path.dirname(os.path.abspath(__file__))
_root_dir = os.path.dirname(_this_dir)
os.makedirs(os.path.join(_root_dir, "data", "uploads"), exist_ok=True)
os.makedirs("data/uploads", exist_ok=True)


@app.get("/health")
def health():
    """Public health probe required by Step 2."""
    db_ok = False
    try:
        db = SessionLocal()
        db.execute(text("SELECT 1"))
        db.close()
        db_ok = True
    except Exception:
        pass

    groq_key = bool(os.getenv("GROQ_API_KEY", "").strip())
    gemini_key = bool(os.getenv("GEMINI_API_KEY", "").strip())

    chroma_loaded = False
    try:
        import chromadb
        chroma_loaded = True
    except Exception:
        pass

    return {
        "status": "ok" if db_ok else "error",
        "db": db_ok,
        "database": engine.dialect.name,
        "groq_key_present": groq_key,
        "gemini_key_present": gemini_key,
        "chroma_loaded": chroma_loaded,
    }
