
import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import get_db, require_role
from app.models.audit import AuditLog
from app.models.complaint import Complaint
from app.models.incident import Incident
from app.models.user import User
from app.services.incident_intelligence import get_compatible_categories
from app.services.priority_prediction import predict_incident_priority
from app.agent.workflow import continue_after_review
from app.ml.categories import canonical_category


router = APIRouter()

REVIEW_ACTION = "incident_match_review_required"

DECISION_ACTIONS = [
    "incident_match_approved",
    "incident_match_rejected",
]


def get_pending_review(
    db: Session,
    complaint_id: uuid.UUID,
) -> AuditLog:
    """Return the latest undecided review event for a complaint."""

    review = (
        db.query(AuditLog)
        .filter(
            AuditLog.entity_type == "complaint",
            AuditLog.entity_id == complaint_id,
            AuditLog.action == REVIEW_ACTION,
        )
        .order_by(AuditLog.created_at.desc())
        .first()
    )

    if review is None:
        raise HTTPException(
            status_code=404,
            detail="No incident match review found for this complaint.",
        )

    decision = (
        db.query(AuditLog)
        .filter(
            AuditLog.entity_type == "complaint",
            AuditLog.entity_id == complaint_id,
            AuditLog.action.in_(DECISION_ACTIONS),
        )
        .first()
    )

    if decision is not None:
        raise HTTPException(
            status_code=409,
            detail="This incident match has already been reviewed.",
        )

    return review


@router.get("/")
def get_pending_reviews(
    db: Session = Depends(get_db),
    admin: User = Depends(require_role("admin")),
):
    """List complaints awaiting admin incident-match decisions."""

    review_events = (
        db.query(AuditLog)
        .filter(
            AuditLog.entity_type == "complaint",
            AuditLog.action == REVIEW_ACTION,
        )
        .order_by(AuditLog.created_at.desc())
        .all()
    )

    decided_ids = {
        row[0]
        for row in (
            db.query(AuditLog.entity_id)
            .filter(
                AuditLog.entity_type == "complaint",
                AuditLog.action.in_(DECISION_ACTIONS),
            )
            .all()
        )
    }

    pending = []
    seen_ids = set()

    for event in review_events:
        complaint_id = event.entity_id

        if not complaint_id or complaint_id in decided_ids:
            continue

        if complaint_id in seen_ids:
            continue

        seen_ids.add(complaint_id)

        complaint = db.get(Complaint, complaint_id)

        if complaint is None or complaint.incident_id is not None:
            continue

        candidate_id = event.details.get("candidate_incident_id")
        candidate = None

        if candidate_id:
            try:
                candidate = db.get(Incident, uuid.UUID(candidate_id))
            except (ValueError, TypeError):
                candidate = None

        pending.append({
            "complaint_id": str(complaint.id),
            "title": complaint.title,
            "description": complaint.description,
            "category": complaint.category,
            "created_at": complaint.created_at,
            "candidate_incident_id": (
                str(candidate.id) if candidate else None
            ),
            "candidate_incident_title": (
                candidate.title if candidate else None
            ),
            "similarity_score": event.details.get("similarity_score"),
            "review_created_at": event.created_at,
        })

    return {
        "total_pending": len(pending),
        "reviews": pending,
    }


@router.post("/{complaint_id}/approve")
def approve_incident_match(
    complaint_id: uuid.UUID,
    db: Session = Depends(get_db),
    admin: User = Depends(require_role("admin")),
):
    """Approve the AI-suggested incident match."""

    try:
        complaint = (
            db.query(Complaint)
            .filter(Complaint.id == complaint_id)
            .with_for_update()
            .first()
        )

        if complaint is None:
            raise HTTPException(
                status_code=404,
                detail="Complaint not found.",
            )

        if complaint.incident_id is not None:
            raise HTTPException(
                status_code=409,
                detail="Complaint is already linked to an incident.",
            )

        review = get_pending_review(db, complaint_id)

        candidate_id = review.details.get("candidate_incident_id")

        if not candidate_id:
            raise HTTPException(
                status_code=400,
                detail="The review event has no candidate incident.",
            )

        try:
            candidate_uuid = uuid.UUID(candidate_id)
        except (ValueError, TypeError):
            raise HTTPException(
                status_code=400,
                detail="Invalid candidate incident ID.",
            )

        candidate = (
            db.query(Incident)
            .filter(Incident.id == candidate_uuid)
            .with_for_update()
            .first()
        )

        if candidate is None:
            raise HTTPException(
                status_code=404,
                detail="Suggested incident no longer exists.",
            )

        if candidate.status in ["resolved", "closed"]:
            raise HTTPException(
                status_code=409,
                detail="Cannot link a complaint to a closed incident.",
            )

        complaint_category = (
            complaint.category.strip().lower()
            if complaint.category
            else None
        )

        candidate_category = (
            candidate.category.strip().lower()
            if candidate.category
            else None
        )

        if complaint_category and candidate_category:
            compatible_categories = get_compatible_categories(
                complaint_category
            )

            if candidate_category not in compatible_categories:
                raise HTTPException(
                    status_code=409,
                    detail="Complaint and incident categories are not compatible.",
                )

        complaint.incident_id = candidate.id
        complaint.status = "submitted"

        db.add(AuditLog(
            actor_id=admin.id,
            actor_type="user",
            action="incident_match_approved",
            entity_type="complaint",
            entity_id=complaint.id,
            details={
                "candidate_incident_id": str(candidate.id),
                "similarity_score": review.details.get("similarity_score"),
            },
        ))
        db.flush()
        continue_after_review(db, complaint)

        db.commit()

        return {
            "message": "Incident match approved successfully.",
            "complaint_id": str(complaint.id),
            "incident_id": str(candidate.id),
        }

    except HTTPException:
        db.rollback()
        raise

    except Exception:
        db.rollback()
        raise


@router.post("/{complaint_id}/reject")
def reject_incident_match(
    complaint_id: uuid.UUID,
    db: Session = Depends(get_db),
    admin: User = Depends(require_role("admin")),
):
    """Reject the suggested match and create a separate incident."""

    try:
        complaint = (
            db.query(Complaint)
            .filter(Complaint.id == complaint_id)
            .with_for_update()
            .first()
        )

        if complaint is None:
            raise HTTPException(
                status_code=404,
                detail="Complaint not found.",
            )

        if complaint.incident_id is not None:
            raise HTTPException(
                status_code=409,
                detail="Complaint is already linked to an incident.",
            )

        review = get_pending_review(db, complaint_id)

        priority_result = predict_incident_priority(
            title=complaint.title,
            description=complaint.description,
            category=complaint.category,
        )

        predicted_priority = priority_result["predicted_priority"]

        incident = Incident(
            title=complaint.title,
            description=complaint.description,
            category=canonical_category(complaint.category) or "Other",
            priority=predicted_priority,
            ai_predicted_priority=predicted_priority,
            ai_priority_reason=priority_result["reason"],
            status="open",
            location_id=complaint.location_id,
            coordinates=complaint.coordinates,
        )

        db.add(incident)
        db.flush()

        complaint.incident_id = incident.id
        complaint.status = "submitted"

        db.add(AuditLog(
            actor_id=admin.id,
            actor_type="user",
            action="incident_match_rejected",
            entity_type="complaint",
            entity_id=complaint.id,
            details={
                "suggested_incident_id": review.details.get(
                    "candidate_incident_id"
                ),
                "new_incident_id": str(incident.id),
                "similarity_score": review.details.get("similarity_score"),
                "priority_recommendation": priority_result,
                "reason": "Admin determined this is a separate incident.",
            },
        ))
        db.flush()
        continue_after_review(db, complaint)

        db.commit()

        return {
            "message": "Suggested match rejected. A new incident was created.",
            "complaint_id": str(complaint.id),
            "new_incident_id": str(incident.id),
            "priority": incident.priority,
        }

    except HTTPException:
        db.rollback()
        raise

    except Exception:
        db.rollback()
        raise
