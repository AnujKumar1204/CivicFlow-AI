"""Shared endpoints: campus data, live AI preview, notifications, audit log."""
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db, require_role
from app.ml import classifier
from app.ml.categories import CATEGORIES
from app.models.audit import AuditLog
from app.models.location import CampusLocation
from app.models.notification import Notification
from app.models.user import User
from app.services.priority_prediction import predict_incident_priority

router = APIRouter()


class PreviewRequest(BaseModel):
    title: str = Field(default="", max_length=200)
    description: str = Field(min_length=5, max_length=5000)


@router.get("/campus/locations", tags=["Campus"])
def campus_locations(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rows = db.query(CampusLocation, func.ST_Y(CampusLocation.coordinates), func.ST_X(CampusLocation.coordinates)).order_by(CampusLocation.name)
    return [
        {"id": str(loc.id), "name": loc.name, "building_code": loc.building_code,
         "description": loc.description, "latitude": lat, "longitude": lng}
        for loc, lat, lng in rows
    ]


@router.get("/campus/categories", tags=["Campus"])
def categories(user: User = Depends(get_current_user)):
    return [{"name": name, **info} for name, info in CATEGORIES.items()]


@router.post("/ai/preview", tags=["AI"])
def ai_preview(payload: PreviewRequest, user: User = Depends(require_role("student", "admin"))):
    """What the AI thinks of a complaint while the student is typing. Nothing is saved."""
    text = f"{payload.title}. {payload.description}".strip(". ")
    result = classifier.classify(text)
    priority = predict_incident_priority(payload.title, payload.description, result["category"])
    return {
        "category": result["category"],
        "confidence": result["confidence"],
        "alternatives": result["alternatives"],
        "department": CATEGORIES[result["category"]]["department"],
        "priority": priority["predicted_priority"],
        "priority_reason": priority["reason"],
    }


@router.get("/notifications", tags=["Notifications"])
def my_notifications(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rows = (
        db.query(Notification)
        .filter(Notification.user_id == user.id)
        .order_by(Notification.created_at.desc())
        .limit(50)
        .all()
    )
    return {
        "unread": sum(1 for n in rows if not n.is_read),
        "items": [
            {"id": str(n.id), "title": n.title, "message": n.message, "type": n.notification_type,
             "is_read": n.is_read, "created_at": n.created_at}
            for n in rows
        ],
    }


@router.post("/notifications/read", tags=["Notifications"])
def mark_read(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    db.query(Notification).filter(Notification.user_id == user.id, Notification.is_read.is_(False)).update(
        {Notification.is_read: True, Notification.read_at: datetime.now(timezone.utc)}, synchronize_session=False
    )
    db.commit()
    return {"ok": True}


@router.get("/admin/audit", tags=["Audit"])
def audit_log(
    q: str | None = None,
    limit: int = Query(200, ge=1, le=500),
    db: Session = Depends(get_db),
    admin: User = Depends(require_role("admin")),
):
    query = db.query(AuditLog, User.full_name).outerjoin(User, User.id == AuditLog.actor_id)
    if q and q.strip():
        term = f"%{q.strip()}%"
        query = query.filter(or_(AuditLog.action.ilike(term), AuditLog.entity_type.ilike(term),
                                 AuditLog.actor_type.ilike(term)))
    rows = query.order_by(AuditLog.created_at.desc()).limit(limit).all()
    return [
        {"id": str(log.id), "action": log.action, "actor_type": log.actor_type, "actor_name": name,
         "entity_type": log.entity_type, "entity_id": str(log.entity_id) if log.entity_id else None,
         "details": log.details, "created_at": log.created_at}
        for log, name in rows
    ]
