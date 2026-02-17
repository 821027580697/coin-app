"""FastAPI application entry point — production-grade configuration."""
import logging
import sys
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.database import engine, Base
from app.middleware import setup_middleware
from app.routes import auth, strategies, orders, portfolio, alerts, market
from app.routes.websocket import router as ws_router
from app.services.scheduler import start_scheduler, stop_scheduler

settings = get_settings()

# ===== Logging Setup =====
logging.basicConfig(
    level=logging.DEBUG if settings.app_debug else logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
    ],
)
logger = logging.getLogger("coinbot")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifecycle: startup and shutdown hooks."""
    logger.info("CoinBot API starting up...")

    # Create database tables
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("Database tables initialized")

    # Start background scheduler
    start_scheduler()
    logger.info("Background scheduler started")

    yield

    # Shutdown
    stop_scheduler()
    logger.info("Background scheduler stopped")

    await engine.dispose()
    logger.info("Database connections closed")


app = FastAPI(
    title="CoinBot API",
    description="암호화폐 자동매매 봇 API — 업비트 연동",
    version="2.0.0",
    lifespan=lifespan,
    docs_url="/api/docs" if settings.app_debug else None,
    redoc_url="/api/redoc" if settings.app_debug else None,
)

# CORS (must be added before custom middleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins.split(","),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Custom middleware stack (error handlers, logging, rate limiting, gzip, security headers)
setup_middleware(app)

# REST Routes
app.include_router(auth.router, prefix="/api")
app.include_router(strategies.router, prefix="/api")
app.include_router(orders.router, prefix="/api")
app.include_router(portfolio.router, prefix="/api")
app.include_router(alerts.router, prefix="/api")
app.include_router(market.router, prefix="/api")

# WebSocket Routes
app.include_router(ws_router)


@app.get("/api/health")
async def health_check():
    from app.database import redis_client
    try:
        await redis_client.ping()
        redis_ok = True
    except Exception:
        redis_ok = False

    return {
        "status": "ok",
        "service": "coinbot-api",
        "version": "2.0.0",
        "redis": "connected" if redis_ok else "disconnected",
        "scheduler": "running",
    }
