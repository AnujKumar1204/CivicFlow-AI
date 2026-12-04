from pathlib import Path
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from geoalchemy2.elements import WKTElement
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.agent.workflow import process_new_complaint
from app.api.deps import get_db, require_role
from app.ml.categories import canonical_category, category_info
from app.models.audit import AuditLog
from app.models.complaint import Complaint
from app.models.incident import Incident
from app.models.location import CampusLocation
from app.models.staff import StaffProfile
from app.models.task import MaintenanceTask, TaskAssignment
from app.models.user import User

router = APIRouter()

UPLOAD_DIR = Path(__file__).resolve().parents[3] / "uploads" / "complaints"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

MAX_IMAGE_SIZE = 5 * 1024 * 1024  # 5 MB
ALLOWED_IMAGE_TYPES = {
    "image/jpeg": (".jpg", b"\xff\xd8\xff"),
    "image/png": (".png", b"\x89PNG\r\n\x1a\n"),
    "image/webp": (".webp", b"RIFF"),
}


async def save_image(image: UploadFile, folder: Path, url_prefix: str) -> tuple[str, Path]:
    """Validate type, size and file signature, then store the image."""
    if image.content_type not in ALLOWED_IMAGE_TYPES:
        raise HTTPException(status_code=400, detail="Only JPEG, PNG and WEBP images are allowed.")
    image_bytes = await image.read(MAX_IMAGE_SIZE + 1)
    if len(image_bytes) > MAX_IMAGE_SIZE:
        raise HTTPException(status_code=400, detail="Image size must not exceed 5 MB.")
    extension, signature = ALLOWED_IMAGE_TYPES[image.content_type]
    if not image_bytes.startswith(signature):
        raise HTTPException(status_code=400, detail="The uploaded file does not match its image type.")
    if image.content_type == "image/webp" and image_bytes[8:12] != b"WEBP":
        raise HTTPException(status_code=400, detail="Invalid WEBP image.")
    folder.mkdir(parents=True, exist_ok=True)
    filename = f"{uuid4().hex}{extension}"
    path = folder / filename
    path.write_bytes(image_bytes)
    return f"{url_prefix}/{filename}", path


def complaint_view(db: Session, complaint: Complaint, latitude=None, longitude=None, detailed=False) -> dict:
    incident = db.get(Incident, complaint.incident_id) if complaint.incident_id else None
    location = db.get(CampusLocation, complaint.location_id) if complaint.location_id else None
    worker = None
    task_status = None
    if incident:
        row = (
            db.query(MaintenanceTask.status, User.full_name, StaffProfile.department)
            .outerjoin(TaskAssignment, (TaskAssignment.task_id == MaintenanceTask.id) & TaskAssignment.is_current.is_(True))
            .outerjoin(StaffProfile, StaffProfile.id == TaskAssignment.staff_id)
            .outerjoin(User, User.id == StaffProfile.user_id)
            .filter(MaintenanceTask.incident_id == incident.id)
            .order_by(MaintenanceTask.created_at.desc())
            .first()
        )
        if row:
            task_status, worker_name, worker_department = row
            if worker_name:
                worker = {"name": worker_name, "department": worker_department}
    report_count = (
        db.query(func.count(Complaint.id)).filter(Complaint.incident_id == incident.id).scalar() if incident else 1
    )
    view = {
        "id": str(complaint.id),
        "title": complaint.title,
        "description": complaint.description,
        "category": complaint.category,
        "department": category_info(complaint.category)["department"] if complaint.category else None,
        "ai_category": complaint.ai_category,
        "ai_category_confidence": complaint.ai_category_confidence,
        "category_source": complaint.category_source,
        "duplicate_score": complaint.duplicate_score,
        "status": complaint.status,
        "reporter_id": str(complaint.reporter_id),
        "location_id": str(complaint.location_id) if complaint.location_id else None,
        "location_name": location.name if location else None,
        "incident_id": str(complaint.incident_id) if complaint.incident_id else None,
        "incident_status": incident.status if incident else None,
        "priority": incident.priority if incident else None,
        "priority_reason": incident.ai_priority_reason if incident else None,
        "report_count": report_count,
        "is_linked_duplicate": report_count > 1,
        "task_status": task_status,
        "assigned_worker": worker,
        "image_url": complaint.image_url,
        "created_at": complaint.created_at,
        "latitude": latitude,
        "longitude": longitude,
    }
    if detailed:
        trace = (
            db.query(AuditLog.details)
            .filter(AuditLog.entity_type == "complaint", AuditLog.entity_id == complaint.id,
                    AuditLog.action == "agent_pipeline_completed")
            .order_by(AuditLog.created_at)
            .all()
        )
        view["agent_trace"] = [step for (details,) in trace for step in details.get("trace", [])]
    return view


@router.post("", status_code=status.HTTP_201_CREATED)
async def submit_complaint(
    title: str = Form(..., min_length=5, max_length=200),
    description: str = Form(..., min_length=10),
    category: str | None = Form(None),
    location_id: UUID | None = Form(None),
    latitude: float | None = Form(None),
    longitude: float | None = Form(None),
    image: UploadFile | None = File(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("student")),
):
    title = title.strip()
    description = description.strip()

    if len(title) < 5:
        raise HTTPException(status_code=400, detail="Title must contain at least 5 characters.")
    if len(description) < 10:
        raise HTTPException(status_code=400, detail="Description must contain at least 10 characters.")
    if (latitude is None) != (longitude is None):
        raise HTTPException(status_code=400, detail="Provide both latitude and longitude.")
    if location_id is None and latitude is None:
        raise HTTPException(status_code=400, detail="Provide a campus location or GPS coordinates.")
    if latitude is not None and not -90 <= latitude <= 90:
        raise HTTPException(status_code=400, detail="Invalid latitude.")
    if longitude is not None and not -180 <= longitude <= 180:
        raise HTTPException(status_code=400, detail="Invalid longitude.")

    chosen_category = None
    if category and category.strip():
        chosen_category = canonical_category(category)
        if chosen_category is None:
            raise HTTPException(status_code=400, detail="Unknown category.")

    campus_location = None
    if location_id is not None:
        campus_location = db.get(CampusLocation, location_id)
        if campus_location is None:
            raise HTTPException(status_code=404, detail="Selected campus location was not found.")

    coordinates = None
    if latitude is not None and longitude is not None:
        coordinates = WKTElement(f"POINT({longitude} {latitude})", srid=4326)
    elif campus_location is not None and campus_location.coordinates is not None:
        latitude, longitude = (
            db.query(func.ST_Y(CampusLocation.coordinates), func.ST_X(CampusLocation.coordinates))
            .filter(CampusLocation.id == campus_location.id)
            .one()
        )
        coordinates = WKTElement(f"POINT({longitude} {latitude})", srid=4326)

    image_url = None
    saved_image_path = None
    if image is not None and image.filename:
        image_url, saved_image_path = await save_image(image, UPLOAD_DIR, "/uploads/complaints")

    complaint = Complaint(
        title=title,
        description=description,
        category=chosen_category,
        status="submitted",
        reporter_id=current_user.id,
        location_id=location_id,
        coordinates=coordinates,
        image_url=image_url,
    )

    try:
        db.add(complaint)
        db.flush()
        result = process_new_complaint(db, complaint)
        db.commit()
        db.refresh(complaint)
    except Exception:
        db.rollback()
        if saved_image_path and saved_image_path.exists():
            saved_image_path.unlink()
        raise

    return {
        **complaint_view(db, complaint, latitude, longitude),
        "classification": result.get("classification"),
        "duplicate": result.get("duplicate"),
        "agent_trace": result.get("trace", []),
    }


@router.get("/my")
def get_my_complaints(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("student")),
):
    results = (
        db.query(Complaint, func.ST_Y(Complaint.coordinates), func.ST_X(Complaint.coordinates))
        .filter(Complaint.reporter_id == current_user.id)
        .order_by(Complaint.created_at.desc())
        .all()
    )
    return [complaint_view(db, c, lat, lng) for c, lat, lng in results]


@router.get("/{complaint_id}")
def get_complaint_by_id(
    complaint_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("student", "staff", "admin")),
):
    result = (
        db.query(Complaint, func.ST_Y(Complaint.coordinates), func.ST_X(Complaint.coordinates))
        .filter(Complaint.id == complaint_id)
        .first()
    )
    if result is None:
        raise HTTPException(status_code=404, detail="Complaint not found.")
    complaint, latitude, longitude = result
    if current_user.role == "student" and complaint.reporter_id != current_user.id:
        raise HTTPException(status_code=403, detail="You are not allowed to view this complaint.")
    return complaint_view(db, complaint, latitude, longitude, detailed=True)
