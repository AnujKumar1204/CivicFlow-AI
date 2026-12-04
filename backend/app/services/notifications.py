from sqlalchemy.orm import Session

from app.models.complaint import Complaint
from app.models.notification import Notification
from app.models.staff import StaffProfile
from app.models.user import User


def notify(db: Session, user_id, title: str, message: str, kind: str = "general", task_id=None) -> None:
    db.add(
        Notification(
            user_id=user_id,
            title=title,
            message=message,
            notification_type=kind,
            task_id=task_id,
        )
    )


def notify_admins(db: Session, title: str, message: str, kind: str = "admin_alert", task_id=None) -> None:
    for (admin_id,) in db.query(User.id).filter(User.role == "admin", User.is_active.is_(True)).all():
        notify(db, admin_id, title, message, kind, task_id)


def notify_staff(db: Session, staff_profile_id, title: str, message: str, kind: str, task_id=None) -> None:
    staff = db.get(StaffProfile, staff_profile_id)
    if staff:
        notify(db, staff.user_id, title, message, kind, task_id)


def notify_incident_reporters(db: Session, incident_id, title: str, message: str, kind: str = "complaint_update") -> None:
    """Notify every student whose complaint is linked to this incident (once each)."""
    reporters = {
        reporter_id
        for (reporter_id,) in db.query(Complaint.reporter_id).filter(Complaint.incident_id == incident_id).all()
    }
    for reporter_id in reporters:
        notify(db, reporter_id, title, message, kind)
