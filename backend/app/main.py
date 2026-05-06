from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
import structlog

from app.core.config import settings
from app.core.database import create_db_and_tables
from app.api import webhook, invoices, masters, export

log = structlog.get_logger()


@asynccontextmanager
async def lifespan(app: FastAPI):
    log.info("starting_tallysync", debug=settings.DEBUG)
    create_db_and_tables()
    yield
    log.info("shutdown")


app = FastAPI(
    title="TallySync API",
    description="WhatsApp → Tally reconciliation engine for Indian CAs",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"] if settings.DEBUG else ["https://your-dashboard-domain.com"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

PREFIX = settings.API_PREFIX

app.include_router(webhook.router, prefix=f"{PREFIX}/webhook", tags=["WhatsApp"])
app.include_router(invoices.router, prefix=f"{PREFIX}/invoices", tags=["Invoices"])
app.include_router(masters.router, prefix=f"{PREFIX}/masters", tags=["Masters"])
app.include_router(export.router, prefix=f"{PREFIX}/export", tags=["Export"])


@app.get("/health")
def health():
    return {"status": "ok", "version": "0.1.0"}
