import logging
import socket
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.database import get_engine
from app.models import Base
from app.routers import auth, enquiries, properties, upload, users

logger = logging.getLogger(__name__)
settings = get_settings()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    if get_settings().auto_create_tables:
        try:
            eng = get_engine()
            async with eng.begin() as conn:
                await conn.run_sync(Base.metadata.create_all)
            logger.info("Database tables ensured (SQLAlchemy create_all).")
        except socket.gaierror as e:
            logger.error(
                "Database hostname could not be resolved (DNS / getaddrinfo). "
                "Check DATABASE_URL host spelling, internet/VPN, stray spaces in .env, and "
                "URL-encode special characters in the password (@ → %%40, # → %%23). "
                "Supabase: use the host from Settings → Database (URI), not placeholders."
            )
            raise RuntimeError("Database host unreachable — see log message above.") from e
    else:
        logger.info("Skipping auto_create_tables (AUTO_CREATE_TABLES=false).")
    yield


app = FastAPI(title="PropertyHub API", version="1.0.0", lifespan=lifespan)

origins = [o.strip() for o in settings.cors_origins.split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router, prefix="/api")
app.include_router(properties.router, prefix="/api")
app.include_router(enquiries.router, prefix="/api")
app.include_router(users.router, prefix="/api")
app.include_router(upload.router, prefix="/api")


@app.get("/health")
async def health():
    return {"status": "ok"}
