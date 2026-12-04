
from datetime import datetime
from uuid import UUID
from datetime import datetime, timezone

from app.models.audit import AuditLog
from app.models.staff import StaffProfile
from app.models.task import MaintenanceTask, TaskAssignment
from app.schemas.complaint_status import ComplaintStatusUpdate
from pydantic import BaseModel, ConfigDict


class ComplaintResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str
    description: str
    category: str | None
    status: str
    reporter_id: UUID
    location_id: UUID | None
    incident_id: UUID | None
    image_url: str | None
    created_at: datetime
    latitude: float | None = None
    longitude: float | None = None
