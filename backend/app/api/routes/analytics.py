from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import func, extract, Date, cast
from sqlalchemy.orm import Session

from app.api.deps import get_db, require_role
from app.models.incident import Incident
from app.models.complaint import Complaint
from app.models.location import CampusLocation
from app.models.task import MaintenanceTask


router = APIRouter()


@router.get("/overview")
def get_analytics_overview(
    db: Session = Depends(get_db),
    current_user=Depends(require_role("admin")),
):
    # --------------------------------------------------
    # 1. Incident counts
    # --------------------------------------------------

    total_incidents = db.query(func.count(Incident.id)).scalar() or 0

    category_counts = (
        db.query(
            Incident.category,
            func.count(Incident.id).label("count"),
        )
        .group_by(Incident.category)
        .order_by(func.count(Incident.id).desc())
        .all()
    )

    priority_counts = (
        db.query(
            Incident.priority,
            func.count(Incident.id).label("count"),
        )
        .group_by(Incident.priority)
        .all()
    )

    status_counts = (
        db.query(
            Incident.status,
            func.count(Incident.id).label("count"),
        )
        .group_by(Incident.status)
        .all()
    )

    # --------------------------------------------------
    # 2. Daily incident trend - last 7 days
    # --------------------------------------------------

    incident_date = cast(Incident.created_at, Date)
    cutoff_date = datetime.now(timezone.utc) - timedelta(days=6)

    daily_trends = (
        db.query(
            incident_date.label("date"),
            func.count(Incident.id).label("count"),
        )
        .filter(
            Incident.created_at >= cutoff_date
        )
        .group_by(incident_date)
        .order_by(incident_date)
        .all()
    )

    # --------------------------------------------------
    # 3. Complaint statistics
    # --------------------------------------------------

    total_complaints = (
        db.query(func.count(Complaint.id)).scalar() or 0
    )

    linked_complaints = (
        db.query(func.count(Complaint.id))
        .filter(Complaint.incident_id.isnot(None))
        .scalar()
        or 0
    )

    # --------------------------------------------------
    # 4. Maintenance task statistics
    # --------------------------------------------------

    total_tasks = (
        db.query(func.count(MaintenanceTask.id)).scalar() or 0
    )

    completed_tasks = (
        db.query(func.count(MaintenanceTask.id))
        .filter(MaintenanceTask.status == "completed")
        .scalar()
        or 0
    )

    overdue_tasks = (
        db.query(func.count(MaintenanceTask.id))
        .filter(
            MaintenanceTask.due_at < func.now(),
            MaintenanceTask.status.notin_(["completed", "cancelled"]),
        )
        .scalar()
        or 0
    )

    average_work_duration = (
        db.query(func.avg(MaintenanceTask.actual_duration_minutes))
        .filter(MaintenanceTask.actual_duration_minutes.isnot(None))
        .scalar()
    )

    average_completion_time = (
        db.query(
            func.avg(
                extract(
                    "epoch",
                    MaintenanceTask.completed_at - MaintenanceTask.created_at,
                ) / 60
            )
        )
        .filter(
            MaintenanceTask.completed_at.isnot(None),
            MaintenanceTask.status == "completed",
        )
        .scalar()
    )

    # --------------------------------------------------
    # 5. Most reported campus locations
    # --------------------------------------------------

    location_counts = (
        db.query(
            CampusLocation.id,
            CampusLocation.name,
            CampusLocation.building_code,
            func.count(Incident.id).label("incident_count"),
        )
        .join(
            Incident,
            Incident.location_id == CampusLocation.id,
        )
        .group_by(
            CampusLocation.id,
            CampusLocation.name,
            CampusLocation.building_code,
        )
        .order_by(func.count(Incident.id).desc())
        .limit(5)
        .all()
    )

    # --------------------------------------------------
    # 6. Response
    # --------------------------------------------------

    return {
        "summary": {
            "total_incidents": total_incidents,
            "total_complaints": total_complaints,
            "linked_complaints": linked_complaints,
            "total_tasks": total_tasks,
            "completed_tasks": completed_tasks,
            "overdue_tasks": overdue_tasks,
            "average_work_duration_minutes": (
                round(float(average_work_duration), 2)
                if average_work_duration is not None
                else None
            ),
            "average_completion_time_minutes": (
                round(float(average_completion_time), 2)
                if average_completion_time is not None
                else None
            ),
        },
        "incidents_by_category": [
            {"category": category, "count": count}
            for category, count in category_counts
        ],
        "incidents_by_priority": [
            {"priority": priority, "count": count}
            for priority, count in priority_counts
        ],
        "incidents_by_status": [
            {"status": status, "count": count}
            for status, count in status_counts
        ],
        "daily_incident_trends": [
            {
                "date": date.isoformat(),
                "count": count,
            }
            for date, count in daily_trends
        ],
        "top_locations": [
            {
                "location_id": str(location_id),
                "name": name,
                "building_code": building_code,
                "incident_count": count,
            }
            for location_id, name, building_code, count in location_counts
        ],
    }