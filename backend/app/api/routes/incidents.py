import uuid
from datetime import datetime, timezone, timedelta
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.api.deps import get_db, require_role
from app.models.audit import AuditLog
from app.models.complaint import Complaint
from app.models.incident import Incident
from app.models.task import MaintenanceTask, TaskAssignment
from app.services.task_generation import PRIORITY_SLA_HOURS
from app.models.user import User

router = APIRouter()


class IncidentStatusUpdate(BaseModel):
    status: Literal[
        "under_review",
        "acknowledged",
        "in_progress",
        "resolved",
        "closed",
    ]

class IncidentPriorityUpdate(BaseModel):
    priority: Literal["low", "medium", "high", "critical"]


class IncidentNoteRequest(BaseModel):
    note_type: Literal["resolution", "closure"]
    note: str = Field(min_length=5, max_length=2000)


ALLOWED_TRANSITIONS = {
    "open": ["under_review"],
    "under_review": ["acknowledged"],
    "acknowledged": ["in_progress"],
    "in_progress": ["resolved"],
    "resolved": ["closed"],
    "closed": [],
}


@router.patch("/{incident_id}/status")
def update_incident_status(
    incident_id: uuid.UUID,
    payload: IncidentStatusUpdate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_role("admin")),
):
    """Change an incident's status with lifecycle validation."""

    try:
        incident = (
            db.query(Incident)
            .filter(Incident.id == incident_id)
            .with_for_update()
            .first()
        )

        if incident is None:
            raise HTTPException(
                status_code=404,
                detail="Incident not found.",
            )

        old_status = incident.status
        new_status = payload.status

        allowed = ALLOWED_TRANSITIONS.get(old_status, [])

        if new_status not in allowed:
            raise HTTPException(
                status_code=409,
                detail=(
                    f"Cannot change incident status from "
                    f"'{old_status}' to '{new_status}'."
                ),
            )

        task = (
            db.query(MaintenanceTask)
            .filter(MaintenanceTask.incident_id == incident.id)
            .with_for_update()
            .first()
        )

        if new_status == "in_progress":
            if task is None:
                raise HTTPException(
                    status_code=409,
                    detail="Generate a maintenance task before starting this incident.",
                )

            allowed_task_statuses = [
                "assigned",
                "accepted",
                "in_progress",
                "pending_verification",
                "completed",
            ]

            if task.status not in allowed_task_statuses:
                raise HTTPException(
                    status_code=409,
                    detail="The maintenance task must be assigned before the incident can start.",
                )

        if new_status == "resolved":
            if task is None:
                raise HTTPException(
                    status_code=409,
                    detail="This incident has no maintenance task.",
                )

            if task.status != "completed" or task.verified_at is None:
                raise HTTPException(
                    status_code=409,
                    detail="The maintenance task must be completed and admin-verified before resolving the incident.",
                )

        incident.status = new_status

        db.add(
            AuditLog(
                actor_id=admin.id,
                actor_type="user",
                action="incident_status_changed",
                entity_type="incident",
                entity_id=incident.id,
                details={
                    "previous_status": old_status,
                    "new_status": new_status,
                    "maintenance_task_id": (
                        str(task.id) if task else None
                    ),
                },
            )
        )

        db.commit()

        return {
            "message": "Incident status updated successfully.",
            "incident_id": str(incident.id),
            "previous_status": old_status,
            "current_status": incident.status,
        }

    except HTTPException:
        db.rollback()
        raise
    except Exception:
        db.rollback()
        raise



@router.patch("/{incident_id}/priority")
def update_incident_priority(
    incident_id: uuid.UUID,
    payload: IncidentPriorityUpdate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_role("admin")),
):
    """Allow an administrator to override incident priority
    and synchronize an eligible maintenance task.
    """

    try:
        incident = (
            db.query(Incident)
            .filter(Incident.id == incident_id)
            .with_for_update()
            .first()
        )

        if incident is None:
            raise HTTPException(
                status_code=404,
                detail="Incident not found.",
            )

        old_priority = incident.priority
        new_priority = payload.priority

        if old_priority == new_priority:
            db.rollback()
            return {
                "message": "Incident already has this priority.",
                "incident_id": str(incident.id),
                "priority": incident.priority,
                "ai_predicted_priority": incident.ai_predicted_priority,
                "maintenance_task_updated": False,
            }

        incident.priority = new_priority
        incident.priority_overridden = True

        task = (
            db.query(MaintenanceTask)
            .filter(MaintenanceTask.incident_id == incident.id)
            .with_for_update()
            .first()
        )

        task_updated = False
        task_update_reason = "No maintenance task exists."

        if task is not None:
            current_assignment = (
                db.query(TaskAssignment)
                .filter(
                    TaskAssignment.task_id == task.id,
                    TaskAssignment.is_current.is_(True),
                )
                .first()
            )

            if task.status == "open" and current_assignment is None:
                task.priority = new_priority

                if task.created_at is not None:
                    sla_hours = PRIORITY_SLA_HOURS[new_priority]

                    task.due_at = task.created_at + timedelta(
                        hours=sla_hours
                    )

                task_updated = True
                task_update_reason = (
                    "Open, unassigned maintenance task synchronized."
                )

            else:
                task_update_reason = (
                    "Task was not open and unassigned; "
                    "existing task priority was preserved."
                )

        db.add(
            AuditLog(
                actor_id=admin.id,
                actor_type="user",
                action="incident_priority_changed",
                entity_type="incident",
                entity_id=incident.id,
                details={
                    "previous_priority": old_priority,
                    "new_priority": new_priority,
                    "ai_predicted_priority": incident.ai_predicted_priority,
                    "reason": "Administrator override",
                    "maintenance_task_id": (
                        str(task.id) if task else None
                    ),
                    "maintenance_task_updated": task_updated,
                    "maintenance_task_update_reason": task_update_reason,
                },
            )
        )

        db.commit()

        return {
            "message": "Incident priority updated successfully.",
            "incident_id": str(incident.id),
            "previous_priority": old_priority,
            "current_priority": incident.priority,
            "ai_predicted_priority": incident.ai_predicted_priority,
            "ai_priority_reason": incident.ai_priority_reason,
            "maintenance_task_updated": task_updated,
            "maintenance_task_update_reason": task_update_reason,
            "maintenance_task": (
                {
                    "task_id": str(task.id),
                    "priority": task.priority,
                    "due_at": (
                        task.due_at.isoformat()
                        if task.due_at else None
                    ),
                }
                if task else None
            ),
        }

    except HTTPException:
        db.rollback()
        raise

    except Exception:
        db.rollback()
        raise





@router.get("/dashboard/summary")
def get_incident_dashboard_summary(
    db: Session = Depends(get_db),
    admin: User = Depends(require_role("admin")),
):
    """Return high-level incident and maintenance dashboard metrics."""

    now = datetime.now(timezone.utc)

    # Incident counts grouped by lifecycle status
    status_rows = (
        db.query(
            Incident.status,
            func.count(Incident.id),
        )
        .group_by(Incident.status)
        .all()
    )

    status_counts = {
        status: count
        for status, count in status_rows
    }

    total_incidents = sum(status_counts.values())

    # Maintenance task counts grouped by status
    task_status_rows = (
        db.query(
            MaintenanceTask.status,
            func.count(MaintenanceTask.id),
        )
        .group_by(MaintenanceTask.status)
        .all()
    )

    task_status_counts = {
        status: count
        for status, count in task_status_rows
    }

    total_tasks = sum(task_status_counts.values())

    # Tasks currently being worked on or awaiting verification
    active_task_statuses = [
        "assigned",
        "accepted",
        "in_progress",
        "pending_verification",
    ]

    active_tasks = (
        db.query(func.count(MaintenanceTask.id))
        .filter(MaintenanceTask.status.in_(active_task_statuses))
        .scalar()
    ) or 0

    # Overdue tasks that are not yet completed
    overdue_tasks = (
        db.query(func.count(MaintenanceTask.id))
        .filter(
            MaintenanceTask.due_at < now,
            MaintenanceTask.status.notin_([
                "completed",
                "cancelled",
            ]),
        )
        .scalar()
    ) or 0

    # Incidents that do not yet have a maintenance task
    incidents_without_tasks = (
        db.query(func.count(Incident.id))
        .filter(
            ~Incident.id.in_(
                db.query(MaintenanceTask.incident_id)
            )
        )
        .scalar()
    ) or 0

    return {
        "generated_at": now.isoformat(),
        "incidents": {
            "total": total_incidents,
            "open": status_counts.get("open", 0),
            "under_review": status_counts.get("under_review", 0),
            "acknowledged": status_counts.get("acknowledged", 0),
            "in_progress": status_counts.get("in_progress", 0),
            "resolved": status_counts.get("resolved", 0),
            "closed": status_counts.get("closed", 0),
            "status_breakdown": status_counts,
            "without_maintenance_task": incidents_without_tasks,
        },
        "maintenance": {
            "total_tasks": total_tasks,
            "active_tasks": active_tasks,
            "overdue_tasks": overdue_tasks,
            "status_breakdown": task_status_counts,
        },
    }




@router.get("/dashboard/incidents")
def get_dashboard_incidents(
    status_filter: str | None = None,
    priority: str | None = None,
    category: str | None = None,
    search: str | None = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    admin: User = Depends(require_role("admin")),
):
    """Search, filter and paginate incidents for the admin dashboard."""

    query = db.query(Incident)

    # Apply status filter
    if status_filter:
        query = query.filter(Incident.status == status_filter.strip().lower())

    # Apply priority filter
    if priority:
        query = query.filter(Incident.priority == priority.strip().lower())

    # Apply category filter
    if category:
        query = query.filter(
            Incident.category.ilike(category.strip())
        )

    # Search incident title and description
    if search and search.strip():
        search_term = f"%{search.strip()}%"
        query = query.filter(
            or_(
                Incident.title.ilike(search_term),
                Incident.description.ilike(search_term),
            )
        )

    total = query.count()

    incidents = (
        query
        .order_by(Incident.created_at.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )

    incident_ids = [incident.id for incident in incidents]

    tasks_by_incident = {}
    complaint_counts = {}

    if incident_ids:
        tasks = (
            db.query(MaintenanceTask)
            .filter(MaintenanceTask.incident_id.in_(incident_ids))
            .order_by(MaintenanceTask.created_at.desc())
            .all()
        )

        for task in tasks:
            tasks_by_incident.setdefault(
                task.incident_id, []
            ).append({
                "task_id": str(task.id),
                "title": task.title,
                "status": task.status,
                "priority": task.priority,
                "due_at": task.due_at,
                "verified_at": task.verified_at,
            })

        count_rows = (
            db.query(
                Complaint.incident_id,
                func.count(Complaint.id),
            )
            .filter(Complaint.incident_id.in_(incident_ids))
            .group_by(Complaint.incident_id)
            .all()
        )

        complaint_counts = {
            incident_id: count
            for incident_id, count in count_rows
        }

    results = []

    for incident in incidents:
        results.append({
            "incident_id": str(incident.id),
            "title": incident.title,
            "description": incident.description,
            "category": incident.category,
            "priority": incident.priority,
            "ai_predicted_priority": incident.ai_predicted_priority,
            "ai_priority_reason": incident.ai_priority_reason,
            "status": incident.status,
            
            "created_at": incident.created_at,
            "complaint_count": complaint_counts.get(incident.id, 0),
            "maintenance_tasks": tasks_by_incident.get(
                incident.id, []
            ),
        })

    return {
        "total": total,
        "skip": skip,
        "limit": limit,
        "incidents": results,
    }





@router.post("/{incident_id}/notes")
def add_incident_note(
    incident_id: uuid.UUID,
    payload: IncidentNoteRequest,
    db: Session = Depends(get_db),
    admin: User = Depends(require_role("admin")),
):
    """Add an auditable resolution or closure note."""

    try:
        incident = (
            db.query(Incident)
            .filter(Incident.id == incident_id)
            .with_for_update()
            .first()
        )

        if incident is None:
            raise HTTPException(
                status_code=404,
                detail="Incident not found.",
            )

        note = payload.note.strip()

        if len(note) < 5:
            raise HTTPException(
                status_code=422,
                detail="Note must contain at least 5 characters.",
            )

        if payload.note_type == "resolution":
            if incident.status not in ["resolved", "closed"]:
                raise HTTPException(
                    status_code=409,
                    detail="Resolution notes can only be added to resolved or closed incidents.",
                )

            action = "incident_resolution_note_added"

        else:
            if incident.status != "closed":
                raise HTTPException(
                    status_code=409,
                    detail="Closure notes can only be added to closed incidents.",
                )

            action = "incident_closure_note_added"

        audit = AuditLog(
            actor_id=admin.id,
            actor_type="user",
            action=action,
            entity_type="incident",
            entity_id=incident.id,
            details={
                "note_type": payload.note_type,
                "note": note,
                "incident_status": incident.status,
            },
        )

        db.add(audit)
        db.flush()

        response = {
            "message": "Incident note added successfully.",
            "incident_id": str(incident.id),
            "note_type": payload.note_type,
            "note_id": str(audit.id),
        }

        db.commit()

        return response

    except HTTPException:
        db.rollback()
        raise

    except Exception:
        db.rollback()
        raise


@router.get("/map")
def incidents_for_map(
    db: Session = Depends(get_db),
    admin: User = Depends(require_role("admin")),
):
    """All incidents with coordinates and report counts (map + hotspots)."""
    rows = (
        db.query(Incident, func.ST_Y(Incident.coordinates), func.ST_X(Incident.coordinates))
        .filter(Incident.coordinates.isnot(None))
        .all()
    )
    counts = dict(
        db.query(Complaint.incident_id, func.count(Complaint.id)).group_by(Complaint.incident_id).all()
    )
    return [
        {
            "incident_id": str(incident.id),
            "title": incident.title,
            "category": incident.category,
            "priority": incident.priority,
            "status": incident.status,
            "escalated": incident.escalated,
            "latitude": lat,
            "longitude": lng,
            "report_count": counts.get(incident.id, 0),
        }
        for incident, lat, lng in rows
    ]


@router.get("/{incident_id}")
def incident_detail(
    incident_id: uuid.UUID,
    db: Session = Depends(get_db),
    admin: User = Depends(require_role("admin")),
):
    """Incident with its complaints (and AI predictions), tasks, assignment history and agent decisions."""
    from app.models.location import CampusLocation
    from app.models.staff import StaffProfile

    row = (
        db.query(Incident, func.ST_Y(Incident.coordinates), func.ST_X(Incident.coordinates))
        .filter(Incident.id == incident_id)
        .first()
    )
    if row is None:
        raise HTTPException(status_code=404, detail="Incident not found.")
    incident, lat, lng = row
    location = db.get(CampusLocation, incident.location_id) if incident.location_id else None

    complaints = []
    for c, c_lat, c_lng, name in (
        db.query(Complaint, func.ST_Y(Complaint.coordinates), func.ST_X(Complaint.coordinates), User.full_name)
        .join(User, User.id == Complaint.reporter_id)
        .filter(Complaint.incident_id == incident.id)
        .order_by(Complaint.created_at)
    ):
        trace = (
            db.query(AuditLog.details)
            .filter(AuditLog.entity_id == c.id, AuditLog.action == "agent_pipeline_completed")
            .order_by(AuditLog.created_at)
            .all()
        )
        complaints.append({
            "complaint_id": str(c.id),
            "title": c.title,
            "description": c.description,
            "reporter": name,
            "category": c.category,
            "ai_category": c.ai_category,
            "ai_category_confidence": c.ai_category_confidence,
            "category_source": c.category_source,
            "duplicate_score": c.duplicate_score,
            "image_url": c.image_url,
            "latitude": c_lat,
            "longitude": c_lng,
            "created_at": c.created_at,
            "agent_trace": [step for (d,) in trace for step in d.get("trace", [])],
        })

    tasks = []
    for task in db.query(MaintenanceTask).filter(MaintenanceTask.incident_id == incident.id).order_by(MaintenanceTask.created_at):
        history = []
        for a, staff, user in (
            db.query(TaskAssignment, StaffProfile, User)
            .join(StaffProfile, StaffProfile.id == TaskAssignment.staff_id)
            .join(User, User.id == StaffProfile.user_id)
            .filter(TaskAssignment.task_id == task.id)
            .order_by(TaskAssignment.assigned_at)
        ):
            history.append({
                "assignment_id": str(a.id),
                "staff_id": str(staff.id),
                "staff_name": user.full_name,
                "department": staff.department,
                "status": a.assignment_status,
                "is_current": a.is_current,
                "assigned_at": a.assigned_at,
                "reason": a.reassignment_reason,
            })
        decisions = [
            {"action": action, "details": details, "created_at": created_at, "actor_type": actor_type}
            for action, details, created_at, actor_type in db.query(
                AuditLog.action, AuditLog.details, AuditLog.created_at, AuditLog.actor_type
            ).filter(AuditLog.entity_id == task.id).order_by(AuditLog.created_at)
        ]
        tasks.append({
            "task_id": str(task.id),
            "title": task.title,
            "status": task.status,
            "priority": task.priority,
            "due_at": task.due_at,
            "rejection_count": task.rejection_count,
            "blocked_reason": task.blocked_reason,
            "completion_notes": task.completion_notes,
            "before_image_url": task.before_image_url,
            "after_image_url": task.after_image_url,
            "verified_at": task.verified_at,
            "assignments": history,
            "decisions": decisions,
        })

    return {
        "incident_id": str(incident.id),
        "title": incident.title,
        "description": incident.description,
        "category": incident.category,
        "priority": incident.priority,
        "ai_predicted_priority": incident.ai_predicted_priority,
        "ai_priority_reason": incident.ai_priority_reason,
        "priority_overridden": incident.priority_overridden,
        "escalated": incident.escalated,
        "status": incident.status,
        "created_at": incident.created_at,
        "location_name": location.name if location else None,
        "latitude": lat,
        "longitude": lng,
        "complaints": complaints,
        "tasks": tasks,
    }
