
# from datetime import datetime

# from sqlalchemy import func
# from sqlalchemy.orm import Session

# from app.models.staff import (
#     StaffProfile,
#     StaffSkill,
#     Skill,
#     StaffAvailability,
# )
# from app.models.task import TaskAssignment


# CATEGORY_REQUIRED_SKILLS = {
#     "plumbing": ["plumbing", "pipe repair"],
#     "drainage": ["drainage maintenance", "plumbing", "pipe repair"],
#     "electrical": ["electrical repair", "lighting maintenance"],
#     "housekeeping": ["cleaning", "sanitation"],
#     "cleaning": ["cleaning", "sanitation"],
#     "carpentry": ["carpentry", "furniture repair", "door repair"],
#     "it support": ["network troubleshooting", "computer repair"],
#     "network": ["network troubleshooting"],
# }

# MIN_PROFICIENCY = 3

# ACTIVE_ASSIGNMENT_STATUSES = [
#     "assigned",
#     "accepted",
#     "in_progress",
# ]

# def get_next_available_shift(
#     db: Session,
#     staff_id,
#     current_time: datetime,
# ) -> datetime | None:
#     """
#     Find the next scheduled shift start within the next 7 days.
#     """

#     current_clock_time = current_time.time().replace(tzinfo=None)

#     for day_offset in range(8):
#         candidate_date = current_time.date()

#         from datetime import timedelta
#         candidate_date += timedelta(days=day_offset)

#         availability = (
#             db.query(StaffAvailability)
#             .filter(
#                 StaffAvailability.staff_id == staff_id,
#                 StaffAvailability.day_of_week == candidate_date.weekday(),
#                 StaffAvailability.is_available.is_(True),
#             )
#             .first()
#         )

#         if availability is None:
#             continue

#         # If today's shift has already ended, skip it.
#         if (
#             day_offset == 0
#             and current_clock_time >= availability.end_time
#         ):
#             continue

#         # If today's shift has not started, it is the next shift.
#         if (
#             day_offset == 0
#             and current_clock_time >= availability.start_time
#         ):
#             continue

#         return datetime.combine(
#             candidate_date,
#             availability.start_time,
#             tzinfo=current_time.tzinfo,
#         )

#     return None


# def get_active_task_count(db: Session, staff_id) -> int:
#     return (
#         db.query(func.count(TaskAssignment.id))
#         .filter(
#             TaskAssignment.staff_id == staff_id,
#             TaskAssignment.is_current.is_(True),
#             TaskAssignment.assignment_status.in_(
#                 ACTIVE_ASSIGNMENT_STATUSES
#             ),
#         )
#         .scalar()
#         or 0
#     )


# def evaluate_staff_for_task(
#     db: Session,
#     staff: StaffProfile,
#     task_category: str,
#     current_time: datetime | None = None,
# ) -> dict:
#     now = current_time or datetime.now().astimezone()
#     category = task_category.strip().lower()

#     required_skills = CATEGORY_REQUIRED_SKILLS.get(category)

#     reasons = []
#     matched_skills = []

#     if not required_skills:
#         return {
#             "eligible": False,
#             "staff_id": str(staff.id),
#             "reasons": [
#                 f"No skill mapping configured for category: {category}"
#             ],
#             "matched_skills": [],
#             "active_tasks": get_active_task_count(db, staff.id),
#             "max_active_tasks": staff.max_active_tasks,
#         }

#     # Check skills and proficiency.
#     skill_records = (
#         db.query(Skill.name, StaffSkill.proficiency_level)
#         .join(StaffSkill, StaffSkill.skill_id == Skill.id)
#         .filter(StaffSkill.staff_id == staff.id)
#         .all()
#     )

#     for skill_name, proficiency in skill_records:
#         if (
#             skill_name.strip().lower() in required_skills
#             and proficiency >= MIN_PROFICIENCY
#         ):
#             matched_skills.append({
#                 "skill": skill_name,
#                 "proficiency": proficiency,
#             })

#     if not matched_skills:
#         reasons.append(
#             "No matching skill at the required proficiency level."
#         )

#     # Check duty status.
#     if not staff.is_on_duty:
#         reasons.append("Staff member is currently off duty.")

#     # Check weekly availability.
#     availability = (
#         db.query(StaffAvailability)
#         .filter(
#             StaffAvailability.staff_id == staff.id,
#             StaffAvailability.day_of_week == now.weekday(),
#             StaffAvailability.is_available.is_(True),
#         )
#         .first()
#     )

#     current_clock_time = now.time().replace(tzinfo=None)

#     next_available_at=None
#     availability_status="unavailable"

#     if not staff.is_on_duty:
#         reasons.append("Staff member is currently off duty.")

#     elif availability is None:
#         reasons.append("Staff member is not scheduled to work today")

#         next_available_at=get_next_available_shift(
#             db, staff.id, now
#         )

#         if next_available_at:
#             availability_status="next_shift"
#     else:
#         if(
#             availability.start_time
#             <= current_clock_time
#             <= availability.end_time
#         ):
#             availability_status="available_now"
#         else:
#             reasons.append("Current time is outside working hours.")

#             next_available_at=get_next_available_shift(
#                 db, staff.id, now
#             )

#             if next_available_at:
#                 availability_status="next_shift"       


#     # Check current workload.
#     active_tasks = get_active_task_count(db, staff.id)

#     if active_tasks >= staff.max_active_tasks:
#         reasons.append(
#             "Staff member has reached maximum active task capacity."
#         )

#     return {
#         "eligible": len(reasons) == 0,
#         "staff_id": str(staff.id),
#         "reasons": reasons,
#         "matched_skills": matched_skills,
#         "active_tasks": active_tasks,
#         "max_active_tasks": staff.max_active_tasks,
#     }


# def get_eligible_staff_for_task(
#     db: Session,
#     task_category: str,
#     current_time: datetime | None = None,
# ) -> list[dict]:
#     staff_members = (
#         db.query(StaffProfile)
#         .filter(StaffProfile.is_on_duty.is_(True))
#         .all()
#     )

#     results = []

#     for staff in staff_members:
#         evaluation = evaluate_staff_for_task(
#             db=db,
#             staff=staff,
#             task_category=task_category,
#             current_time=current_time,
#         )

#         evaluation["department"] = staff.department
#         evaluation["designation"] = staff.designation

#         if evaluation["eligible"]:
#             results.append(evaluation)

#     return results





from app.models.user import User

from datetime import datetime, timedelta

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.staff import (
    StaffProfile,
    StaffSkill,
    Skill,
    StaffAvailability,
)
from app.models.task import TaskAssignment


from app.ml.categories import CATEGORIES

# Category (lower-case) -> skills that qualify a worker for it
CATEGORY_REQUIRED_SKILLS = {
    name.lower(): info["skills"] for name, info in CATEGORIES.items()
}

MIN_PROFICIENCY = 3

ACTIVE_ASSIGNMENT_STATUSES = [
    "assigned",
    "accepted",
    "in_progress",
]


def get_active_task_count(db: Session, staff_id) -> int:
    return (
        db.query(func.count(TaskAssignment.id))
        .filter(
            TaskAssignment.staff_id == staff_id,
            TaskAssignment.is_current.is_(True),
            TaskAssignment.assignment_status.in_(
                ACTIVE_ASSIGNMENT_STATUSES
            ),
        )
        .scalar()
        or 0
    )


def get_next_available_shift(
    db: Session,
    staff_id,
    current_time: datetime,
) -> datetime | None:
    """
    Find the next scheduled shift start within the next 7 days.

    Returns None when no future shift is found.
    """

    current_clock_time = current_time.time().replace(tzinfo=None)

    for day_offset in range(8):
        candidate_date = current_time.date() + timedelta(
            days=day_offset
        )

        availability = (
            db.query(StaffAvailability)
            .filter(
                StaffAvailability.staff_id == staff_id,
                StaffAvailability.day_of_week == candidate_date.weekday(),
                StaffAvailability.is_available.is_(True),
            )
            .first()
        )

        if availability is None:
            continue

        # Skip today's shift if it has already ended.
        if (
            day_offset == 0
            and current_clock_time >= availability.end_time
        ):
            continue

        # If today's shift has not started, it is the next shift.
        if (
            day_offset == 0
            and current_clock_time < availability.start_time
        ):
            return datetime.combine(
                candidate_date,
                availability.start_time,
                tzinfo=current_time.tzinfo,
            )

        # Future dates are eligible shift dates.
        if day_offset > 0:
            return datetime.combine(
                candidate_date,
                availability.start_time,
                tzinfo=current_time.tzinfo,
            )

    return None


def evaluate_staff_for_task(
    db: Session,
    staff: StaffProfile,
    task_category: str,
    current_time: datetime | None = None,
) -> dict:
    now = current_time or datetime.now().astimezone()
    category = task_category.strip().lower()

    required_skills = CATEGORY_REQUIRED_SKILLS.get(category)

    reasons = []
    matched_skills = []

    next_available_at = None
    availability_status = "unavailable"

    active_tasks = get_active_task_count(db, staff.id)
#added some line

    active_account=(
        db.query(User.id)
        .filter(
            User.id == staff.user_id,
            User.is_active.is_(True),
        )
        .first()
    )

    if active_account is None:
        reasons.append("Staff member's account is inactive.")

#closed those lines

    # Handle categories without configured skill mappings.
    if not required_skills:
        return {
            "eligible": False,
            "staff_id": str(staff.id),
            "reasons": [
                f"No skill mapping configured for category: {category}"
            ],
            "matched_skills": [],
            "active_tasks": active_tasks,
            "max_active_tasks": staff.max_active_tasks,
            "availability_status": availability_status,
            "next_available_at": None,
        }

    # --------------------------------------------------
    # 1. Check staff skills and proficiency.
    # --------------------------------------------------

    skill_records = (
        db.query(Skill.name, StaffSkill.proficiency_level)
        .join(StaffSkill, StaffSkill.skill_id == Skill.id)
        .filter(StaffSkill.staff_id == staff.id)
        .all()
    )

    for skill_name, proficiency in skill_records:
        if (
            skill_name.strip().lower() in required_skills
            and proficiency >= MIN_PROFICIENCY
        ):
            matched_skills.append({
                "skill": skill_name,
                "proficiency": proficiency,
            })

    if not matched_skills:
        reasons.append(
            "No matching skill at the required proficiency level."
        )

    # --------------------------------------------------
    # 2. Check duty status.
    # --------------------------------------------------

    if not staff.is_on_duty:
        reasons.append("Staff member is currently off duty.")

    else:
        # --------------------------------------------------
        # 3. Check weekly availability.
        # --------------------------------------------------

        availability = (
            db.query(StaffAvailability)
            .filter(
                StaffAvailability.staff_id == staff.id,
                StaffAvailability.day_of_week == now.weekday(),
                StaffAvailability.is_available.is_(True),
            )
            .first()
        )

        current_clock_time = now.time().replace(tzinfo=None)

        if availability is None:
            reasons.append(
                "Staff member is not scheduled to work today."
            )

            next_available_at = get_next_available_shift(
                db=db,
                staff_id=staff.id,
                current_time=now,
            )

            if next_available_at:
                availability_status = "next_shift"

        elif (
            availability.start_time
            <= current_clock_time
            < availability.end_time
        ):
            availability_status = "available_now"

        else:
            reasons.append(
                "Current time is outside working hours."
            )

            next_available_at = get_next_available_shift(
                db=db,
                staff_id=staff.id,
                current_time=now,
            )

            if next_available_at:
                availability_status = "next_shift"

    # --------------------------------------------------
    # 4. Check current workload and capacity.
    # --------------------------------------------------

    if active_tasks >= staff.max_active_tasks:
        reasons.append(
            "Staff member has reached maximum active task capacity."
        )

    # --------------------------------------------------
    # 5. Return complete eligibility evaluation.
    # --------------------------------------------------

    return {
        "eligible": len(reasons) == 0,
        "staff_id": str(staff.id),
        "reasons": reasons,
        "matched_skills": matched_skills,
        "active_tasks": active_tasks,
        "max_active_tasks": staff.max_active_tasks,
        "availability_status": availability_status,
        "next_available_at": (
            next_available_at.isoformat()
            if next_available_at
            else None
        ),
    }


def get_eligible_staff_for_task(
    db: Session,
    task_category: str,
    current_time: datetime | None = None,
) -> list[dict]:

    # staff_members = (
    #     db.query(StaffProfile)
    #     .filter(StaffProfile.is_on_duty.is_(True))
    #     .all()
    # )

    #start

    staff_members = (
        db.query(StaffProfile)
        .join(User, User.id == StaffProfile.user_id)
        .filter(
            User.is_active.is_(True),
            StaffProfile.is_on_duty.is_(True),
        )
        .all()
    )
    #end

    results = []

    for staff in staff_members:
        evaluation = evaluate_staff_for_task(
            db=db,
            staff=staff,
            task_category=task_category,
            current_time=current_time,
        )

        evaluation["department"] = staff.department
        evaluation["designation"] = staff.designation

        if evaluation["eligible"]:
            results.append(evaluation)

    return results

