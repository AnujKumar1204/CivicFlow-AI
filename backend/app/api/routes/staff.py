import uuid
from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.agent.workflow import handle_rejection, on_completion_submitted, on_task_started
from app.api.deps import get_db, require_role
from app.api.routes.complaints import save_image
from app.models.audit import AuditLog
from app.models.complaint import Complaint
from app.models.incident import Incident
from app.models.location import CampusLocation
from app.models.staff import Skill, StaffAvailability, StaffProfile, StaffSkill
from app.models.task import MaintenanceTask, TaskAssignment
from app.models.user import User

router = APIRouter()

EVIDENCE_DIR = Path(__file__).resolve().parents[3] / "uploads" / "evidence"


class ReasonRequest(BaseModel):
    reason: str = Field(min_length=3, max_length=2000)


class DutyRequest(BaseModel):
    is_on_duty: bool


def get_profile(db: Session, user: User) -> StaffProfile:
    profile = db.query(StaffProfile).filter(StaffProfile.user_id == user.id).first()
    if profile is None:
        raise HTTPException(status_code=404, detail="Staff profile not found for this user.")
    return profile


def load_assignment(db: Session, assignment_id, profile: StaffProfile, expected_status: str):
    """Lock and validate an assignment + its task for a state change."""
    assignment = (
        db.query(TaskAssignment).filter(TaskAssignment.id == assignment_id).with_for_update().first()
    )
    if assignment is None:
        raise HTTPException(status_code=404, detail="Assignment not found.")
    if assignment.staff_id != profile.id:
        raise HTTPException(status_code=403, detail="You cannot update another staff member's assignment.")
    if not assignment.is_current:
        raise HTTPException(status_code=409, detail="This assignment is no longer active.")
    if assignment.assignment_status != expected_status:
        raise HTTPException(
            status_code=409,
            detail=f"This action needs an assignment in '{expected_status}' state "
                   f"(it is '{assignment.assignment_status}').",
        )
    task = db.query(MaintenanceTask).filter(MaintenanceTask.id == assignment.task_id).with_for_update().first()
    if task is None:
        raise HTTPException(status_code=404, detail="Maintenance task not found.")
    return assignment, task


def audit(db: Session, user: User, action: str, task: MaintenanceTask, **details):
    db.add(AuditLog(actor_id=user.id, actor_type="user", action=action, entity_type="maintenance_task",
                    entity_id=task.id, details={"task_title": task.title, **details}))


@router.get("/me")
def get_my_profile(db: Session = Depends(get_db), current_user: User = Depends(require_role("staff"))):
    profile = get_profile(db, current_user)
    skills = (
        db.query(Skill.name, StaffSkill.proficiency_level)
        .join(StaffSkill, StaffSkill.skill_id == Skill.id)
        .filter(StaffSkill.staff_id == profile.id)
        .all()
    )
    shifts = (
        db.query(StaffAvailability)
        .filter(StaffAvailability.staff_id == profile.id)
        .order_by(StaffAvailability.day_of_week)
        .all()
    )
    counts = dict(
        db.query(TaskAssignment.assignment_status, func.count(TaskAssignment.id))
        .filter(TaskAssignment.staff_id == profile.id)
        .group_by(TaskAssignment.assignment_status)
        .all()
    )
    active = (
        db.query(func.count(TaskAssignment.id))
        .filter(TaskAssignment.staff_id == profile.id, TaskAssignment.is_current.is_(True),
                TaskAssignment.assignment_status.in_(["assigned", "accepted", "in_progress"]))
        .scalar()
    )
    return {
        "staff_id": str(profile.id),
        "full_name": current_user.full_name,
        "email": current_user.email,
        "employee_code": profile.employee_code,
        "department": profile.department,
        "designation": profile.designation,
        "is_on_duty": profile.is_on_duty,
        "max_active_tasks": profile.max_active_tasks,
        "active_tasks": active,
        "skills": [{"name": n, "proficiency": p} for n, p in skills],
        "shifts": [
            {"day_of_week": s.day_of_week, "start_time": s.start_time.isoformat(timespec="minutes"),
             "end_time": s.end_time.isoformat(timespec="minutes"), "is_available": s.is_available}
            for s in shifts
        ],
        "history": {
            "completed": counts.get("completed", 0),
            "rejected": counts.get("rejected", 0),
            "total": sum(counts.values()),
        },
    }


@router.patch("/me/duty")
def set_duty(payload: DutyRequest, db: Session = Depends(get_db),
             current_user: User = Depends(require_role("staff"))):
    profile = get_profile(db, current_user)
    profile.is_on_duty = payload.is_on_duty
    db.add(AuditLog(actor_id=current_user.id, actor_type="user", action="staff_duty_changed",
                    entity_type="staff_profile", entity_id=profile.id, details={"is_on_duty": payload.is_on_duty}))
    if payload.is_on_duty:
        from app.agent.workflow import run_allocation_cycle
        run_allocation_cycle(db)
    db.commit()
    return {"is_on_duty": profile.is_on_duty}


@router.get("/my-tasks")
def get_my_tasks(db: Session = Depends(get_db), current_user: User = Depends(require_role("staff"))):
    """All of this worker's assignments (current and past) with task, incident and location details."""
    profile = get_profile(db, current_user)
    rows = (
        db.query(TaskAssignment, MaintenanceTask, Incident, func.ST_Y(Incident.coordinates),
                 func.ST_X(Incident.coordinates))
        .join(MaintenanceTask, TaskAssignment.task_id == MaintenanceTask.id)
        .join(Incident, Incident.id == MaintenanceTask.incident_id)
        .filter(TaskAssignment.staff_id == profile.id)
        .order_by(TaskAssignment.assigned_at.desc())
        .all()
    )
    tasks = []
    for assignment, task, incident, lat, lng in rows:
        location = db.get(CampusLocation, incident.location_id) if incident.location_id else None
        complaints = db.query(Complaint.description, Complaint.image_url).filter(Complaint.incident_id == incident.id).all()
        explanation = db.query(AuditLog.details).filter(
            AuditLog.entity_id == task.id, AuditLog.action.in_(["agent_task_assigned", "task_assignment_approved"])
        ).order_by(AuditLog.created_at.desc()).first()
        tasks.append({
            "assignment_id": str(assignment.id),
            "task_id": str(task.id),
            "title": task.title,
            "description": task.description,
            "category": task.category,
            "priority": task.priority,
            "task_status": task.status,
            "assignment_status": assignment.assignment_status,
            "is_current": assignment.is_current,
            "assigned_at": assignment.assigned_at,
            "accepted_at": assignment.accepted_at,
            "started_at": assignment.started_at,
            "completed_at": assignment.completed_at,
            "reassignment_reason": assignment.reassignment_reason,
            "due_at": task.due_at,
            "estimated_duration_minutes": task.estimated_duration_minutes,
            "blocked_reason": task.blocked_reason,
            "completion_notes": task.completion_notes,
            "before_image_url": task.before_image_url,
            "after_image_url": task.after_image_url,
            "latitude": lat,
            "longitude": lng,
            "location_name": location.name if location else None,
            "report_count": len(complaints),
            "complaint_descriptions": [c.description for c in complaints][:5],
            "complaint_images": [c.image_url for c in complaints if c.image_url][:3],
            "explanation": explanation[0].get("explanation") if explanation else None,
        })
    return {
        "staff_id": str(profile.id),
        "staff_name": current_user.full_name,
        "total_tasks": len(tasks),
        "tasks": tasks,
    }


@router.post("/assignments/{assignment_id}/accept")
def accept_assignment(assignment_id: uuid.UUID, db: Session = Depends(get_db),
                      current_user: User = Depends(require_role("staff"))):
    profile = get_profile(db, current_user)
    try:
        assignment, task = load_assignment(db, assignment_id, profile, "assigned")
        if task.status != "assigned":
            raise HTTPException(status_code=409, detail="This task cannot be accepted in its current state.")
        assignment.assignment_status = "accepted"
        assignment.accepted_at = datetime.now(timezone.utc)
        task.status = "accepted"
        audit(db, current_user, "task_assignment_accepted", task, assignment_id=str(assignment.id))
        db.commit()
        return {"message": "Task accepted.", "task_status": task.status, "assignment_status": assignment.assignment_status}
    except Exception:
        db.rollback()
        raise


@router.post("/assignments/{assignment_id}/reject")
def reject_assignment(assignment_id: uuid.UUID, payload: ReasonRequest, db: Session = Depends(get_db),
                      current_user: User = Depends(require_role("staff"))):
    """Decline an assignment with a reason; the agent reassigns the task to someone else."""
    profile = get_profile(db, current_user)
    try:
        assignment, task = load_assignment(db, assignment_id, profile, "assigned")
        assignment.assignment_status = "rejected"
        assignment.is_current = False
        assignment.rejected_at = datetime.now(timezone.utc)
        assignment.reassignment_reason = payload.reason.strip()
        audit(db, current_user, "task_assignment_rejected", task, reason=payload.reason.strip())
        db.flush()
        outcome = handle_rejection(db, task)
        db.commit()
        reassigned_to = outcome["assigned"][0]["staff_name"] if outcome.get("assigned") else None
        return {
            "message": (f"Declined. The agent reassigned the task to {reassigned_to}." if reassigned_to else
                        "Declined. The task is waiting for an administrator." if outcome.get("escalated") else
                        "Declined. No other eligible worker right now; the agent will keep trying."),
            "reassigned_to": reassigned_to,
        }
    except Exception:
        db.rollback()
        raise


@router.post("/assignments/{assignment_id}/start")
def start_assignment(assignment_id: uuid.UUID, db: Session = Depends(get_db),
                     current_user: User = Depends(require_role("staff"))):
    profile = get_profile(db, current_user)
    try:
        assignment, task = load_assignment(db, assignment_id, profile, "accepted")
        if task.status != "accepted":
            raise HTTPException(status_code=409, detail="Task is not in accepted status.")
        task.status = "in_progress"
        assignment.assignment_status = "in_progress"
        assignment.started_at = datetime.now(timezone.utc)
        audit(db, current_user, "task_started", task, assignment_id=str(assignment.id))
        on_task_started(db, task)
        db.commit()
        return {"message": "Task started.", "task_status": task.status}
    except Exception:
        db.rollback()
        raise


@router.post("/assignments/{assignment_id}/block")
def block_assignment(assignment_id: uuid.UUID, payload: ReasonRequest, db: Session = Depends(get_db),
                     current_user: User = Depends(require_role("staff"))):
    profile = get_profile(db, current_user)
    try:
        assignment, task = load_assignment(db, assignment_id, profile, "in_progress")
        task.status = "blocked"
        task.blocked_reason = payload.reason.strip()
        audit(db, current_user, "task_blocked", task, reason=task.blocked_reason)
        from app.services.notifications import notify_admins
        notify_admins(db, "Task blocked", f"{task.title}: {task.blocked_reason}", "blocked", task.id)
        db.commit()
        return {"message": "Task marked as blocked. Administrators were notified.", "task_status": task.status}
    except Exception:
        db.rollback()
        raise


@router.post("/assignments/{assignment_id}/resume")
def resume_assignment(assignment_id: uuid.UUID, db: Session = Depends(get_db),
                      current_user: User = Depends(require_role("staff"))):
    profile = get_profile(db, current_user)
    try:
        assignment, task = load_assignment(db, assignment_id, profile, "in_progress")
        if task.status != "blocked":
            raise HTTPException(status_code=409, detail="Task is not blocked.")
        task.status = "in_progress"
        task.blocked_reason = None
        audit(db, current_user, "task_resumed", task)
        db.commit()
        return {"message": "Work resumed.", "task_status": task.status}
    except Exception:
        db.rollback()
        raise


@router.post("/assignments/{assignment_id}/complete")
async def complete_assignment(
    assignment_id: uuid.UUID,
    completion_notes: str = Form(..., min_length=5, max_length=5000),
    before_image: UploadFile | None = File(None),
    after_image: UploadFile | None = File(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("staff")),
):
    """Submit completion with notes and before/after photos; an admin then verifies it."""
    profile = get_profile(db, current_user)
    if after_image is None or not after_image.filename:
        raise HTTPException(status_code=400, detail="An 'after' photo is required as completion evidence.")
    saved = []
    try:
        assignment, task = load_assignment(db, assignment_id, profile, "in_progress")
        if task.status != "in_progress":
            raise HTTPException(status_code=409, detail="Task is not currently in progress.")
        if before_image is not None and before_image.filename:
            url, path = await save_image(before_image, EVIDENCE_DIR, "/uploads/evidence")
            task.before_image_url = url
            saved.append(path)
        url, path = await save_image(after_image, EVIDENCE_DIR, "/uploads/evidence")
        task.after_image_url = url
        saved.append(path)

        now = datetime.now(timezone.utc)
        actual_duration = (
            max(0, int((now - assignment.started_at).total_seconds() / 60)) if assignment.started_at else None
        )
        task.completion_notes = completion_notes.strip()
        task.actual_duration_minutes = actual_duration
        task.completed_at = now
        task.status = "pending_verification"
        assignment.assignment_status = "completed"
        assignment.completed_at = now
        audit(db, current_user, "task_completion_submitted", task, assignment_id=str(assignment.id),
              actual_duration_minutes=actual_duration, completion_notes=task.completion_notes)
        on_completion_submitted(db, task)
        db.commit()
        return {"message": "Submitted for admin verification.", "task_status": task.status}
    except Exception:
        db.rollback()
        for path in saved:
            path.unlink(missing_ok=True)
        raise
