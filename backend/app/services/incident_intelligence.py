"""
Incident intelligence: decide whether a new complaint belongs to an existing
incident, needs admin review, or starts a new incident.

Candidate incidents are found with PostGIS (same category, still open, recent,
nearby or same building). The decision itself is the ML team's duplicate rule
in app/ml/duplicate.py (Sentence Transformers + address + distance).
"""
from datetime import datetime, timedelta, timezone

from geoalchemy2 import Geography
from sqlalchemy import cast, func, or_, select
from sqlalchemy.orm import Session

from app.ml import duplicate as ml_duplicate
from app.ml.categories import canonical_category
from app.models.audit import AuditLog
from app.models.complaint import Complaint
from app.models.incident import Incident
from app.models.location import CampusLocation
from app.services.priority_prediction import predict_incident_priority

CANDIDATE_RADIUS_METERS = 200
MATCH_TIME_WINDOW_HOURS = 72
MAX_CANDIDATES = 50
REVIEW_ACTION = "incident_match_review_required"


def get_complaint_text(title: str, description: str) -> str:
    """Combine title and description for semantic comparison."""
    return f"{title.strip()}. {description.strip()}"


def get_compatible_categories(category: str) -> set[str]:
    """Only incidents of the same category can be duplicates (Decision.py rule)."""
    return {category.strip().lower()}


def acquire_incident_matching_lock(db: Session, category: str) -> None:
    """
    Serialize incident matching per category so two simultaneous reports of
    the same problem cannot both create a new incident. The PostgreSQL
    transaction-level lock is released on commit/rollback.
    """
    db.execute(
        select(func.pg_advisory_xact_lock(func.hashtextextended(f"incident-matching:{category.lower()}", 0)))
    )


def _address(db: Session, location_id) -> str:
    if location_id is None:
        return ""
    location = db.get(CampusLocation, location_id)
    return f"{location.name} ({location.building_code})" if location else ""


def _lat_lng(db: Session, geometry):
    if geometry is None:
        return None, None
    row = db.execute(select(func.ST_Y(geometry), func.ST_X(geometry))).first()
    return (row[0], row[1]) if row else (None, None)


def match_complaint(db: Session, complaint: Complaint) -> dict:
    """
    Returns {"decision": "linked" | "review" | "new", "incident": Incident | None,
             "scores": {...}, "candidates_checked": n}
    The complaint's incident_id is set for "linked" and "new".
    """
    category = canonical_category(complaint.category) or complaint.category or "Other"

    if complaint.coordinates is None and complaint.location_id is None:
        incident = create_incident(db, complaint, category)
        return {"decision": "new", "incident": incident, "scores": None, "candidates_checked": 0}

    acquire_incident_matching_lock(db, category)

    location_conditions = []
    if complaint.coordinates is not None:
        location_conditions.append(
            func.ST_DWithin(
                cast(Incident.coordinates, Geography),
                cast(complaint.coordinates, Geography),
                CANDIDATE_RADIUS_METERS,
            )
        )
    if complaint.location_id is not None:
        location_conditions.append(Incident.location_id == complaint.location_id)

    cutoff = datetime.now(timezone.utc) - timedelta(hours=MATCH_TIME_WINDOW_HOURS)
    candidates = (
        db.query(Incident, func.ST_Y(Incident.coordinates), func.ST_X(Incident.coordinates))
        .filter(
            func.lower(Incident.category) == category.lower(),
            Incident.created_at >= cutoff,
            Incident.status.notin_(["resolved", "closed"]),
            or_(*location_conditions),
        )
        .order_by(Incident.created_at.desc())
        .limit(MAX_CANDIDATES)
        .all()
    )

    if not candidates:
        incident = create_incident(db, complaint, category)
        return {"decision": "new", "incident": incident, "scores": None, "candidates_checked": 0}

    lat, lng = _lat_lng(db, complaint.coordinates)
    result = ml_duplicate.decide(
        {
            "complaint_text": get_complaint_text(complaint.title, complaint.description),
            "address": _address(db, complaint.location_id),
            "latitude": lat,
            "longitude": lng,
            "category": category,
        },
        [
            {
                "incident_id": incident.id,
                "complaint_text": get_complaint_text(incident.title, incident.description),
                "address": _address(db, incident.location_id),
                "latitude": inc_lat,
                "longitude": inc_lng,
                "category": canonical_category(incident.category) or incident.category,
            }
            for incident, inc_lat, inc_lng in candidates
        ],
    )

    scores = None
    if result["status"] != "NEW_INCIDENT":
        scores = {
            "incident_id": str(result["incident_id"]),
            "complaint_similarity": result["complaint_similarity"],
            "address_similarity": result["address_similarity"],
            "distance_metres": result["distance"],
        }
        complaint.duplicate_score = result["complaint_similarity"]

    if result["status"] == "DUPLICATE":
        incident = db.get(Incident, result["incident_id"])
        complaint.incident_id = incident.id
        return {"decision": "linked", "incident": incident, "scores": scores, "candidates_checked": len(candidates)}

    if result["status"] == "REVIEW":
        # Uncertain: never merged automatically. The complaint waits without an
        # incident until an admin approves or rejects the suggested match.
        db.add(
            AuditLog(
                actor_type="system",
                action=REVIEW_ACTION,
                entity_type="complaint",
                entity_id=complaint.id,
                details={
                    "candidate_incident_id": str(result["incident_id"]),
                    "similarity_score": result["complaint_similarity"],
                    "address_similarity": result["address_similarity"],
                    "distance_metres": result["distance"],
                    "reason": "Possible duplicate below the automatic-link threshold.",
                },
            )
        )
        complaint.status = "under_review"
        return {"decision": "review", "incident": None, "scores": scores, "candidates_checked": len(candidates)}

    incident = create_incident(db, complaint, category)
    return {"decision": "new", "incident": incident, "scores": scores, "candidates_checked": len(candidates)}


def link_complaint_to_incident(db: Session, complaint: Complaint) -> Incident | None:
    """Backwards-compatible wrapper used by older code paths."""
    return match_complaint(db, complaint)["incident"]


def create_incident(db: Session, complaint: Complaint, category: str | None) -> Incident:
    """Create a new incident with a rule-based priority recommendation."""
    prediction = predict_incident_priority(
        title=complaint.title,
        description=complaint.description,
        category=category,
    )
    predicted_priority = prediction["predicted_priority"]
    incident = Incident(
        title=complaint.title,
        description=complaint.description,
        category=category or "Other",
        priority=predicted_priority,
        ai_predicted_priority=predicted_priority,
        ai_priority_reason=prediction["reason"],
        status="open",
        location_id=complaint.location_id,
        coordinates=complaint.coordinates,
    )
    db.add(incident)
    db.flush()
    complaint.incident_id = incident.id
    return incident
