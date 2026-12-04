
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.models.incident import Incident
from app.models.task import MaintenanceTask


# Estimated work duration by incident category.
from app.ml.categories import category_info, canonical_category


# Target resolution times by priority.
PRIORITY_SLA_HOURS = {
    "critical": 2,
    "high": 8,
    "medium": 24,
    "low": 72,
}


def generate_task_for_incident(
    db: Session,
    incident_id,
) -> tuple[MaintenanceTask, bool]:
    """
    Generate one maintenance task for an incident.

    Returns:
        (task, created)

        created=True  -> A new task was created.
        created=False -> An existing task was returned.

    The incident row is locked to prevent concurrent requests
    from generating duplicate tasks for the same incident.

    The caller is responsible for committing the transaction.
    """

    # Lock the incident before checking for an existing task.
    incident = (
        db.query(Incident)
        .filter(Incident.id == incident_id)
        .with_for_update()
        .first()
    )

    if incident is None:
        raise ValueError("Incident not found.")

    if incident.status in ["resolved","closed"]:
        raise ValueError(
            "Cannot generate a maintenance task for a closed incident."
        )

    # Prevent duplicate task generation.
    existing_task = (
        db.query(MaintenanceTask)
        .filter(MaintenanceTask.incident_id == incident.id)
        .first()
    )

    if existing_task:
        return existing_task, False

    category = canonical_category(incident.category) or incident.category
    priority = incident.priority.strip().lower()

    estimated_duration = category_info(category)["duration_minutes"]
    sla_hours = PRIORITY_SLA_HOURS.get(priority, 24)

    due_at = datetime.now(timezone.utc) + timedelta(
        hours=sla_hours
    )

    task = MaintenanceTask(
        incident_id=incident.id,
        title=f"Resolve: {incident.title}"[:200],
        description=incident.description,
        category=category,
        priority=priority,
        status="open",
        estimated_duration_minutes=estimated_duration,
        due_at=due_at,
    )

    db.add(task)
    db.flush()

    return task, True
