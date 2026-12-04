
import uuid
from datetime import time

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import get_db, require_role
from app.core.security import hash_password
from app.models.audit import AuditLog
from app.models.staff import (
    StaffProfile,
    StaffSkill,
    Skill,
    StaffAvailability,
)
from app.models.user import User


router = APIRouter(
    prefix="/admin/users",
    tags=["User Management"],
)


# --------------------------------------------------
# REQUEST SCHEMAS
# --------------------------------------------------

class StaffSkillInput(BaseModel):
    skill_id: uuid.UUID
    proficiency_level: int = Field(ge=1, le=5)


class StaffCreateRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    email: str = Field(min_length=5, max_length=255)
    password: str = Field(min_length=8, max_length=128)

    employee_code: str = Field(min_length=2, max_length=50)
    department: str = Field(min_length=2, max_length=100)
    designation: str = Field(min_length=2, max_length=100)

    max_active_tasks: int = Field(default=5, ge=1, le=20)
    skills: list[StaffSkillInput] = Field(min_length=1)


class AdminCreateRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    email: str = Field(min_length=5, max_length=255)
    password: str = Field(min_length=8, max_length=128)


class AccountStatusRequest(BaseModel):
    is_active: bool


# --------------------------------------------------
# HELPERS
# --------------------------------------------------

def normalize_email(email: str) -> str:
    normalized = email.strip().lower()

    if "@" not in normalized or "." not in normalized.split("@")[-1]:
        raise HTTPException(
            status_code=422,
            detail="Please provide a valid email address.",
        )

    return normalized


def check_existing_email(db: Session, email: str):
    existing = db.scalar(
        select(User).where(func.lower(User.email) == email)
    )

    if existing:
        raise HTTPException(
            status_code=409,
            detail="Email is already registered.",
        )


def create_audit_log(
    db: Session,
    actor: User,
    action: str,
    entity_type: str,
    entity_id,
    details: dict,
):
    db.add(
        AuditLog(
            actor_id=actor.id,
            actor_type="user",
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            details=details,
        )
    )


# --------------------------------------------------
# LIST AVAILABLE SKILLS
# --------------------------------------------------

@router.get("/skills")
def list_skills(
    db: Session = Depends(get_db),
    admin: User = Depends(require_role("admin")),
):
    skills = db.scalars(
        select(Skill).order_by(Skill.name)
    ).all()

    return [
        {
            "id": str(skill.id),
            "name": skill.name,
            "description": skill.description,
        }
        for skill in skills
    ]


# --------------------------------------------------
# CREATE STAFF ACCOUNT
# --------------------------------------------------

@router.post("/staff", status_code=status.HTTP_201_CREATED)
def create_staff_account(
    data: StaffCreateRequest,
    db: Session = Depends(get_db),
    admin: User = Depends(require_role("admin")),
):
    email = normalize_email(data.email)
    check_existing_email(db, email)

    employee_code = data.employee_code.strip()

    if not employee_code:
        raise HTTPException(
            status_code=422,
            detail="Employee code cannot be empty.",
        )

    existing_code = db.scalar(
        select(StaffProfile).where(
            func.lower(StaffProfile.employee_code)
            == employee_code.lower()
        )
    )

    if existing_code:
        raise HTTPException(
            status_code=409,
            detail="Employee code is already in use.",
        )

    # Reject duplicate skill entries.
    skill_ids = [item.skill_id for item in data.skills]

    if len(skill_ids) != len(set(skill_ids)):
        raise HTTPException(
            status_code=422,
            detail="Duplicate skills are not allowed.",
        )

    skills = db.scalars(
        select(Skill).where(Skill.id.in_(skill_ids))
    ).all()

    if len(skills) != len(skill_ids):
        raise HTTPException(
            status_code=422,
            detail="One or more selected skills do not exist.",
        )

    try:
        user = User(
            full_name=data.full_name.strip(),
            email=email,
            password_hash=hash_password(data.password),
            role="staff",
            is_active=True,
        )

        db.add(user)
        db.flush()

        profile = StaffProfile(
            user_id=user.id,
            employee_code=employee_code,
            department=data.department.strip(),
            designation=data.designation.strip(),
            is_on_duty=True,
            max_active_tasks=data.max_active_tasks,
        )

        db.add(profile)
        db.flush()

        for skill_input in data.skills:
            db.add(
                StaffSkill(
                    staff_id=profile.id,
                    skill_id=skill_input.skill_id,
                    proficiency_level=skill_input.proficiency_level,
                )
            )

        # Default working schedule: Monday to Saturday,
        # 09:00 AM to 05:00 PM.
        for day in range(6):
            db.add(
                StaffAvailability(
                    staff_id=profile.id,
                    day_of_week=day,
                    start_time=time(9, 0),
                    end_time=time(17, 0),
                    is_available=True,
                )
            )

        create_audit_log(
            db=db,
            actor=admin,
            action="staff_account_created",
            entity_type="user",
            entity_id=user.id,
            details={
                "email": email,
                "employee_code": employee_code,
                "department": profile.department,
                "designation": profile.designation,
                "staff_profile_id": str(profile.id),
                "skills": [
                    {
                        "skill_id": str(item.skill_id),
                        "proficiency_level": item.proficiency_level,
                    }
                    for item in data.skills
                ],
            },
        )

        db.commit()
        db.refresh(user)
        db.refresh(profile)

        return {
            "message": "Staff account created successfully.",
            "user": {
                "id": str(user.id),
                "full_name": user.full_name,
                "email": user.email,
                "role": user.role,
                "is_active": user.is_active,
            },
            "staff_profile": {
                "id": str(profile.id),
                "employee_code": profile.employee_code,
                "department": profile.department,
                "designation": profile.designation,
                "max_active_tasks": profile.max_active_tasks,
            },
            "availability": "Monday-Saturday, 09:00-17:00",
        }

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Email or employee code already exists.",
        )

    except Exception:
        db.rollback()
        raise


# --------------------------------------------------
# CREATE ADMIN ACCOUNT
# --------------------------------------------------

@router.post("/admin", status_code=status.HTTP_201_CREATED)
def create_admin_account(
    data: AdminCreateRequest,
    db: Session = Depends(get_db),
    admin: User = Depends(require_role("admin")),
):
    email = normalize_email(data.email)
    check_existing_email(db, email)

    try:
        user = User(
            full_name=data.full_name.strip(),
            email=email,
            password_hash=hash_password(data.password),
            role="admin",
            is_active=True,
        )

        db.add(user)
        db.flush()

        create_audit_log(
            db=db,
            actor=admin,
            action="admin_account_created",
            entity_type="user",
            entity_id=user.id,
            details={
                "email": email,
                "created_by": str(admin.id),
            },
        )

        db.commit()
        db.refresh(user)

        return {
            "message": "Administrator account created successfully.",
            "user": {
                "id": str(user.id),
                "full_name": user.full_name,
                "email": user.email,
                "role": user.role,
                "is_active": user.is_active,
            },
        }

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Email is already registered.",
        )

    except Exception:
        db.rollback()
        raise


# --------------------------------------------------
# LIST ALL ACCOUNTS
# --------------------------------------------------

@router.get("/")
def list_users(
    db: Session = Depends(get_db),
    admin: User = Depends(require_role("admin")),
):
    users = db.scalars(
        select(User).order_by(User.created_at.desc())
    ).all()

    results = []

    for user in users:
        profile = db.scalar(
            select(StaffProfile).where(
                StaffProfile.user_id == user.id
            )
        )

        results.append({
            "id": str(user.id),
            "full_name": user.full_name,
            "email": user.email,
            "role": user.role,
            "is_active": user.is_active,
            "created_at": user.created_at,
            "staff_profile": (
                {
                    "employee_code": profile.employee_code,
                    "department": profile.department,
                    "designation": profile.designation,
                }
                if profile else None
            ),
        })

    return {
        "total": len(results),
        "users": results,
    }


# --------------------------------------------------
# ACTIVATE / DEACTIVATE ACCOUNT
# --------------------------------------------------

@router.patch("/{user_id}/status")
def update_account_status(
    user_id: uuid.UUID,
    data: AccountStatusRequest,
    db: Session = Depends(get_db),
    admin: User = Depends(require_role("admin")),
):
    user = db.get(User, user_id)

    if not user:
        raise HTTPException(
            status_code=404,
            detail="User account not found.",
        )

    if user.id == admin.id and not data.is_active:
        raise HTTPException(
            status_code=400,
            detail="You cannot deactivate your own account.",
        )

    if user.is_active == data.is_active:
        return {
            "message": "Account status is already set to the requested value.",
            "user_id": str(user.id),
            "is_active": user.is_active,
        }

    old_status = user.is_active
    user.is_active = data.is_active

    create_audit_log(
        db=db,
        actor=admin,
        action=(
            "user_account_activated"
            if data.is_active
            else "user_account_deactivated"
        ),
        entity_type="user",
        entity_id=user.id,
        details={
            "previous_status": old_status,
            "new_status": data.is_active,
            "email": user.email,
        },
    )

    db.commit()

    return {
        "message": (
            "Account activated successfully."
            if data.is_active
            else "Account deactivated successfully."
        ),
        "user_id": str(user.id),
        "is_active": user.is_active,
    }
