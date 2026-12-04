import logging
import os
import threading
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.api.routes import (
    analytics,
    auth,
    complaints,
    incident_reviews,
    incidents,
    platform,
    staff,
    tasks,
    user_management,
)
from app.db.session import SessionLocal, engine

log = logging.getLogger("civicflow")
MONITOR_INTERVAL_SECONDS = int(os.getenv("AGENT_MONITOR_INTERVAL_SECONDS", "60"))
_stop = threading.Event()


def _warm_up_models():
    """Load DistilBERT and MiniLM in the background so the first complaint is fast."""
    try:
        from app.ml import classifier, duplicate

        classifier.warm_up()
        duplicate.warm_up()
        log.warning("AI models loaded")
    except Exception:  # the API still works; models load on first request instead
        log.exception("Model warm-up failed")


def _monitor_loop():
    """Agent monitoring: escalate overdue tasks and retry allocation for queued ones."""
    from app.agent.workflow import monitor_tick

    while not _stop.wait(MONITOR_INTERVAL_SECONDS):
        db = SessionLocal()
        try:
            events = monitor_tick(db)
            db.commit()
            if events:
                log.warning("[agent] %s", "; ".join(events))
        except Exception:
            db.rollback()
            log.exception("[agent] monitor tick failed")
        finally:
            db.close()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    _stop.clear()
    threading.Thread(target=_warm_up_models, daemon=True).start()
    if MONITOR_INTERVAL_SECONDS > 0:
        threading.Thread(target=_monitor_loop, daemon=True).start()
    yield
    _stop.set()


app = FastAPI(
    title="CivicFlow AI",
    description="AI-Powered University Complaint Intelligence and Autonomous Workforce Management System",
    version="2.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(","),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(incidents.router, prefix="/incidents", tags=["Incident Management"])
app.include_router(auth.router, prefix="/auth", tags=["Authentication"])
app.include_router(staff.router, prefix="/staff", tags=["Staff Portal"])
app.include_router(complaints.router, prefix="/complaints", tags=["Complaints"])
app.include_router(incident_reviews.router, prefix="/admin/incident-reviews", tags=["Admin Incident Reviews"])
app.include_router(tasks.router, prefix="/tasks", tags=["Maintenance Tasks"])
app.include_router(analytics.router, prefix="/analytics", tags=["Campus Analytics"])
app.include_router(user_management.router)
app.include_router(platform.router)

UPLOADS = Path(__file__).resolve().parents[1] / "uploads"
UPLOADS.mkdir(exist_ok=True)
app.mount("/uploads", StaticFiles(directory=UPLOADS), name="uploads")


@app.get("/")
def home():
    return {"message": "Welcome to CivicFlow AI", "status": "running", "docs": "/docs"}


@app.get("/health")
def health_check():
    return {"status": "healthy", "application": "CivicFlow AI"}


@app.get("/health/database")
def database_health():
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return {"status": "connected", "database": "PostgreSQL"}
    except SQLAlchemyError as error:
        raise HTTPException(status_code=503, detail=f"Database connection failed: {error}")


@app.get("/health/postgis")
def postgis_health():
    try:
        with engine.connect() as connection:
            result = connection.execute(text("SELECT PostGIS_Full_Version()")).scalar_one()
        return {"status": "enabled", "postgis_version": result}
    except SQLAlchemyError as error:
        raise HTTPException(status_code=503, detail=f"PostGIS verification failed: {error}")
