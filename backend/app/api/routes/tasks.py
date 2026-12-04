
import uuid
from pydantic import BaseModel, Field, field_validator
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_db, require_role
from app.models.user import User
from app.models.staff import StaffProfile
from app.models.task import MaintenanceTask, TaskAssignment
from app.models.audit import AuditLog

from app.services.task_generation import generate_task_for_incident
from app.services.assignment_optimizer import optimize_task_assignments
from app.services.staff_eligibility import evaluate_staff_for_task
from datetime import datetime, timezone

from app.agent.workflow import (
    create_assignment,
    monitor_tick,
    on_completion_verified,
)
from app.models.incident import Incident
from app.models.location import CampusLocation

router = APIRouter()


# -----------------------------
# Request schemas
# -----------------------------

class OptimizeRequest(BaseModel):
    task_ids: list[uuid.UUID] = Field(min_length=1)

    @field_validator("task_ids")
    @classmethod
    def task_ids_must_be_unique(cls,value):
        if len(value)!=len(set(value)):
            raise ValueError("Duplicate task IDs are not allowed")
        return value


class ApproveAssignmentRequest(BaseModel):
    staff_id: uuid.UUID


class RejectCompletionRequest(BaseModel):
    reason: str = Field(
        min_length=5,
        max_length=2000,
    )


# -----------------------------
# Generate maintenance task
# -----------------------------

@router.post("/incidents/{incident_id}/generate")
def generate_incident_task(
    incident_id: uuid.UUID,
    db: Session = Depends(get_db),
    admin: User = Depends(require_role("admin")),
):
    """Generate a maintenance task for an incident."""

    try:
        task, created = generate_task_for_incident(
            db=db,
            incident_id=incident_id,
        )

        db.commit()
        db.refresh(task)

        return {
            "message": (
                "Maintenance task created successfully."
                if created
                else "A maintenance task already exists for this incident."
            ),
            "created": created,
            "task": {
                "id": str(task.id),
                "incident_id": str(task.incident_id),
                "title": task.title,
                "category": task.category,
                "priority": task.priority,
                "status": task.status,
                "estimated_duration_minutes": task.estimated_duration_minutes,
                "due_at": task.due_at,
                "created_at": task.created_at,
            },
        }

    except ValueError as exc:
        db.rollback()
        message = str(exc)

        if message == "Incident not found.":
            raise HTTPException(status_code=404, detail=message)

        raise HTTPException(status_code=409, detail=message)

    except Exception:
        db.rollback()
        raise




# -----------------------------
# View unassigned maintenance tasks
# -----------------------------

@router.get("/unassigned")
def get_unassigned_tasks(
    db: Session = Depends(get_db),
    admin: User = Depends(require_role("admin")),
):
    """
    Return maintenance tasks that are waiting for staff assignment.
    """

    tasks = (
        db.query(MaintenanceTask)
        .outerjoin(
            TaskAssignment,
            (TaskAssignment.task_id == MaintenanceTask.id)
            & (TaskAssignment.is_current.is_(True)),
        )
        .filter(
            TaskAssignment.id.is_(None),
            MaintenanceTask.status.in_(["open", "pending"]),
        )
        .order_by(
            MaintenanceTask.created_at.asc()
        )
        .all()
    )

    return {
        "total": len(tasks),
        "tasks": [
            {
                "task_id": str(task.id),
                "incident_id": str(task.incident_id),
                "title": task.title,
                "description": task.description,
                "category": task.category,
                "priority": task.priority,
                "status": task.status,
                "estimated_duration_minutes": (
                    task.estimated_duration_minutes
                ),
                "due_at": task.due_at,
                "created_at": task.created_at,
            }
            for task in tasks
        ],
    }


# -----------------------------
# Optimize task assignments
# -----------------------------

@router.post("/optimize")
def optimize_assignments(
    request: OptimizeRequest,
    db: Session = Depends(get_db),
    admin: User = Depends(require_role("admin")),
):
    """
    Generate assignment recommendations.
    Does not create assignments or modify tasks.
    """

    try:
        result = optimize_task_assignments(
            db=db,
            task_ids=request.task_ids,
        )

        # Add staff names to recommendations.
        for recommendation in result.get("recommendations", []):
            staff = (
                db.query(StaffProfile)
                .filter(
                    StaffProfile.id
                    == uuid.UUID(
                        recommendation["recommended_staff_id"]
                    )
                )
                .first()
            )

            if staff:
                staff_user = (
                    db.query(User)
                    .filter(User.id == staff.user_id)
                    .first()
                )

                recommendation["staff_name"] = (
                    staff_user.full_name if staff_user else None
                )

        return result

    except Exception:
        db.rollback()
        raise


# -----------------------------
# Admin approves assignment
# -----------------------------

@router.post("/{task_id}/approve-assignment")
def approve_task_assignment(
    task_id: uuid.UUID,
    request: ApproveAssignmentRequest,
    db: Session = Depends(get_db),
    admin: User = Depends(require_role("admin")),
):
    """
    Approve a recommended staff member.
    Rechecks eligibility and capacity before saving.
    """

    try:
        # Lock task to prevent simultaneous approvals for it.
        task = (
            db.query(MaintenanceTask)
            .filter(MaintenanceTask.id == task_id)
            .with_for_update()
            .first()
        )

        if task is None:
            raise HTTPException(
                status_code=404,
                detail="Maintenance task not found.",
            )

        if task.status not in ["open", "pending"]:
            raise HTTPException(
                status_code=409,
                detail=f"Task cannot be assigned because its status is '{task.status}'.",
            )

        existing_assignment = (
            db.query(TaskAssignment)
            .filter(
                TaskAssignment.task_id == task.id,
                TaskAssignment.is_current.is_(True),
            )
            .first()
        )

        if existing_assignment:
            raise HTTPException(
                status_code=409,
                detail="This task already has a current assignment.",
            )

        # Lock staff row so concurrent approvals cannot
        # exceed this person's task capacity.
        staff = (
            db.query(StaffProfile)
            .filter(StaffProfile.id == request.staff_id)
            .with_for_update()
            .first()
        )

        if staff is None:
            raise HTTPException(
                status_code=404,
                detail="Staff profile not found.",
            )

        # Recheck current eligibility.
        evaluation = evaluate_staff_for_task(
            db=db,
            staff=staff,
            task_category=task.category,
        )

        if not evaluation["eligible"]:
            raise HTTPException(
                status_code=409,
                detail={
                    "message": "Staff member is no longer eligible.",
                    "reasons": evaluation["reasons"],
                },
            )

        assignment = create_assignment(
            db, task, staff, by="admin",
            explanation="Assigned by administrator", actor_id=admin.id,
        )

        db.commit()

        db.refresh(assignment)
        db.refresh(task)

        staff_user = (
            db.query(User)
            .filter(User.id == staff.user_id)
            .first()
        )

        return {
            "message": "Task assignment approved successfully.",
            "assignment": {
                "id": str(assignment.id),
                "task_id": str(task.id),
                "task_title": task.title,
                "staff_id": str(staff.id),
                "staff_name": (
                    staff_user.full_name if staff_user else None
                ),
                "assignment_status": assignment.assignment_status,
                "is_current": assignment.is_current,
                "assigned_at": assignment.assigned_at,
            },
        }

    except HTTPException:
        db.rollback()
        raise

    except Exception:
        db.rollback()
        raise


# -----------------------------
# View current task assignments
# -----------------------------

@router.get("/assignments")
def get_task_assignments(
    db: Session = Depends(get_db),
    admin: User = Depends(require_role("admin")),
):
    """List task assignments for the admin dashboard."""

    assignments = (
        db.query(TaskAssignment, MaintenanceTask, StaffProfile)
        .join(
            MaintenanceTask,
            TaskAssignment.task_id == MaintenanceTask.id,
        )
        .join(
            StaffProfile,
            TaskAssignment.staff_id == StaffProfile.id,
        )
        .filter(TaskAssignment.is_current.is_(True))
        .order_by(TaskAssignment.assigned_at.desc())
        .all()
    )

    results = []

    for assignment, task, staff in assignments:
        staff_user = (
            db.query(User)
            .filter(User.id == staff.user_id)
            .first()
        )

        results.append({
            "assignment_id": str(assignment.id),
            "task_id": str(task.id),
            "task_title": task.title,
            "category": task.category,
            "priority": task.priority,
            "task_status": task.status,
            "staff_id": str(staff.id),
            "staff_name": (
                staff_user.full_name if staff_user else None
            ),
            "department": staff.department,
            "assignment_status": assignment.assignment_status,
            "assigned_at": assignment.assigned_at,
        })

    return {
        "total": len(results),
        "assignments": results,
    }






# -----------------------------
# Admin verifies task completion
# -----------------------------

@router.post("/{task_id}/verify-completion")
def verify_task_completion(
    task_id: uuid.UUID,
    db: Session = Depends(get_db),
    admin: User = Depends(require_role("admin")),
):
    try:
        task = (
            db.query(MaintenanceTask)
            .filter(MaintenanceTask.id == task_id)
            .with_for_update()
            .first()
        )

        if task is None:
            raise HTTPException(
                status_code=404,
                detail="Maintenance task not found.",
            )

        if task.status != "pending_verification":
            raise HTTPException(
                status_code=409,
                detail="Task is not awaiting verification.",
            )

        assignment = (
            db.query(TaskAssignment)
            .filter(
                TaskAssignment.task_id == task.id,
                TaskAssignment.is_current.is_(True),
                TaskAssignment.assignment_status == "completed",
            )
            .with_for_update()
            .first()
        )

        if assignment is None:
            raise HTTPException(
                status_code=409,
                detail="No completed current assignment found.",
            )

        now = datetime.now(timezone.utc)

        task.status = "completed"
        task.verified_at = now
        task.verified_by = admin.id
        on_completion_verified(db, task)

        db.add(
            AuditLog(
                actor_id=admin.id,
                actor_type="user",
                action="task_completion_verified",
                entity_type="maintenance_task",
                entity_id=task.id,
                details={
                    "assignment_id": str(assignment.id),
                    "verified_by": str(admin.id),
                    "task_title": task.title,
                    "completion_notes": task.completion_notes,
                    "actual_duration_minutes": (
                        task.actual_duration_minutes
                    ),
                },
            )
        )

        db.commit()
        db.refresh(task)

        return {
            "message": "Task completion verified successfully.",
            "task_id": str(task.id),
            "task_status": task.status,
            "verified_at": task.verified_at,
            "verified_by": str(task.verified_by),
        }

    except HTTPException:
        db.rollback()
        raise

    except Exception:
        db.rollback()
        raise


# -----------------------------
# Admin rejects task completion
# -----------------------------

@router.post("/{task_id}/reject-completion")
def reject_task_completion(
    task_id: uuid.UUID,
    request: RejectCompletionRequest,
    db: Session = Depends(get_db),
    admin: User = Depends(require_role("admin")),
):
    try:
        task = (
            db.query(MaintenanceTask)
            .filter(MaintenanceTask.id == task_id)
            .with_for_update()
            .first()
        )

        if task is None:
            raise HTTPException(
                status_code=404,
                detail="Maintenance task not found.",
            )

        if task.status != "pending_verification":
            raise HTTPException(
                status_code=409,
                detail="Task is not awaiting verification.",
            )

        assignment = (
            db.query(TaskAssignment)
            .filter(
                TaskAssignment.task_id == task.id,
                TaskAssignment.is_current.is_(True),
                TaskAssignment.assignment_status == "completed",
            )
            .with_for_update()
            .first()
        )

        if assignment is None:
            raise HTTPException(
                status_code=409,
                detail="No completed current assignment found.",
            )

        reason = request.reason.strip()

        if len(reason) < 5:
            raise HTTPException(
                status_code=422,
                detail="Please provide a meaningful rejection reason.",
            )

        now = datetime.now(timezone.utc)

        # Preserve the rejected submission in the audit history.
        db.add(
            AuditLog(
                actor_id=admin.id,
                actor_type="user",
                action="task_completion_rejected",
                entity_type="maintenance_task",
                entity_id=task.id,
                details={
                    "assignment_id": str(assignment.id),
                    "rejected_by": str(admin.id),
                    "task_title": task.title,
                    "rejection_reason": reason,
                    "previous_completion_notes": task.completion_notes,
                    "previous_actual_duration_minutes": (
                        task.actual_duration_minutes
                    ),
                    "previous_completed_at": (
                        task.completed_at.isoformat()
                        if task.completed_at else None
                    ),
                },
            )
        )

        # Return the task to the same staff member for corrections.
        task.status = "in_progress"
        task.completion_notes = None
        task.actual_duration_minutes = None
        task.completed_at = None

        task.verified_at = None
        task.verified_by = None

        assignment.assignment_status = "in_progress"
        assignment.completed_at = None
        #assignment.started_at = now

        db.commit()
        db.refresh(task)
        db.refresh(assignment)

        return {
            "message": "Completion rejected. Task returned to staff for correction.",
            "task_id": str(task.id),
            "assignment_id": str(assignment.id),
            "task_status": task.status,
            "assignment_status": assignment.assignment_status,
            "rejection_reason": reason,
        }

    except HTTPException:
        db.rollback()
        raise

    except Exception:
        db.rollback()
        raise





class ReassignRequest(BaseModel):
    staff_id: uuid.UUID
    reason: str = Field(default="Reassigned by administrator", max_length=500)


@router.get("/all")
def list_all_tasks(
    db: Session = Depends(get_db),
    admin: User = Depends(require_role("admin")),
):
    """Every task with its current worker, for the admin task board."""
    now = datetime.now(timezone.utc)
    rows = (
        db.query(MaintenanceTask, Incident, TaskAssignment, StaffProfile, User)
        .join(Incident, Incident.id == MaintenanceTask.incident_id)
        .outerjoin(TaskAssignment, (TaskAssignment.task_id == MaintenanceTask.id) & TaskAssignment.is_current.is_(True))
        .outerjoin(StaffProfile, StaffProfile.id == TaskAssignment.staff_id)
        .outerjoin(User, User.id == StaffProfile.user_id)
        .order_by(MaintenanceTask.created_at.desc())
        .all()
    )
    tasks = []
    for task, incident, assignment, staff, user in rows:
        location = db.get(CampusLocation, incident.location_id) if incident.location_id else None
        explanation = db.query(AuditLog.details).filter(
            AuditLog.entity_id == task.id,
            AuditLog.action.in_(["agent_task_assigned", "task_assignment_approved"]),
        ).order_by(AuditLog.created_at.desc()).first()
        tasks.append({
            "task_id": str(task.id),
            "incident_id": str(incident.id),
            "title": task.title,
            "category": task.category,
            "priority": task.priority,
            "status": task.status,
            "due_at": task.due_at,
            "overdue": bool(task.due_at and task.due_at < now
                            and task.status not in ("completed", "cancelled", "pending_verification")),
            "location_name": location.name if location else None,
            "rejection_count": task.rejection_count,
            "needs_admin": task.rejection_count >= 3 and assignment is None,
            "blocked_reason": task.blocked_reason,
            "completion_notes": task.completion_notes,
            "before_image_url": task.before_image_url,
            "after_image_url": task.after_image_url,
            "assignment_id": str(assignment.id) if assignment else None,
            "assignment_status": assignment.assignment_status if assignment else None,
            "staff_id": str(staff.id) if staff else None,
            "staff_name": user.full_name if user else None,
            "department": staff.department if staff else None,
            "explanation": explanation[0].get("explanation") if explanation else None,
            "created_at": task.created_at,
        })
    return {"total": len(tasks), "tasks": tasks}


@router.get("/{task_id}/candidates")
def task_candidates(
    task_id: uuid.UUID,
    db: Session = Depends(get_db),
    admin: User = Depends(require_role("admin")),
):
    """Every staff member with the eligibility check for this task (for manual assignment)."""
    task = db.get(MaintenanceTask, task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Maintenance task not found.")
    results = []
    staff_rows = db.query(StaffProfile, User).join(User, User.id == StaffProfile.user_id).filter(User.is_active.is_(True))
    for staff, user in staff_rows:
        evaluation = evaluate_staff_for_task(db=db, staff=staff, task_category=task.category)
        results.append({
            "staff_id": str(staff.id),
            "name": user.full_name,
            "department": staff.department,
            "eligible": evaluation["eligible"],
            "reasons": evaluation["reasons"],
            "matched_skills": evaluation["matched_skills"],
            "active_tasks": evaluation["active_tasks"],
            "max_active_tasks": evaluation["max_active_tasks"],
        })
    results.sort(key=lambda r: (not r["eligible"], not r["matched_skills"], r["active_tasks"]))
    return results


@router.post("/{task_id}/reassign")
def reassign_task(
    task_id: uuid.UUID,
    request: ReassignRequest,
    db: Session = Depends(get_db),
    admin: User = Depends(require_role("admin")),
):
    """Admin override: withdraw the current assignment (if any) and assign someone else."""
    try:
        task = db.query(MaintenanceTask).filter(MaintenanceTask.id == task_id).with_for_update().first()
        if task is None:
            raise HTTPException(status_code=404, detail="Maintenance task not found.")
        if task.status in ("completed", "cancelled", "pending_verification"):
            raise HTTPException(status_code=409, detail=f"Task is {task.status} and cannot be reassigned.")
        staff = db.get(StaffProfile, request.staff_id)
        if staff is None:
            raise HTTPException(status_code=404, detail="Staff profile not found.")
        evaluation = evaluate_staff_for_task(db=db, staff=staff, task_category=task.category)
        if not evaluation["matched_skills"]:
            # Never assign outside qualifications, even for admins
            raise HTTPException(status_code=409, detail="This worker does not have the skills for this task.")

        current = db.query(TaskAssignment).filter(
            TaskAssignment.task_id == task.id, TaskAssignment.is_current.is_(True)).first()
        if current:
            if current.staff_id == staff.id:
                raise HTTPException(status_code=409, detail="The task is already assigned to this worker.")
            current.is_current = False
            current.reassignment_reason = request.reason
            from app.services.notifications import notify_staff
            notify_staff(db, current.staff_id, "Task withdrawn",
                         f"{task.title} was reassigned by an administrator.", "task_withdrawn", task.id)
        task.status = "open"
        task.blocked_reason = None
        assignment = create_assignment(db, task, staff, by="admin", explanation=request.reason, actor_id=admin.id)
        db.commit()
        return {"message": "Task reassigned.", "assignment_id": str(assignment.id)}
    except HTTPException:
        db.rollback()
        raise
    except Exception:
        db.rollback()
        raise


@router.post("/agent/run")
def run_agent_now(
    db: Session = Depends(get_db),
    admin: User = Depends(require_role("admin")),
):
    """Run one monitoring + allocation cycle immediately."""
    events = monitor_tick(db)
    db.commit()
    return {"events": events}
