
from app.db.session import SessionLocal
from app.models.task import MaintenanceTask
from app.models.staff import StaffProfile
from app.models.user import User
from app.services.staff_eligibility import get_eligible_staff_for_task

db = SessionLocal()

try:
    task = (
        db.query(MaintenanceTask)
        .filter(
            MaintenanceTask.id
            == "eed0b7fd-e338-45e7-a45c-af7b02e28aee"
        )
        .first()
    )

    if not task:
        print("Task not found.")
        raise SystemExit(1)

    print("\nTASK:", task.title)
    print("CATEGORY:", task.category)

    eligible_staff = get_eligible_staff_for_task(
        db=db,
        task_category=task.category,
    )

    print("\nELIGIBLE STAFF MEMBERS")
    print("-" * 50)

    for item in eligible_staff:
        staff = (
            db.query(StaffProfile)
            .filter(StaffProfile.id == item["staff_id"])
            .first()
        )

        user = (
            db.query(User)
            .filter(User.id == staff.user_id)
            .first()
        )

        print("Name:", user.full_name)
        print("Department:", item["department"])
        print("Matched skills:", item["matched_skills"])
        print("Active tasks:", item["active_tasks"])
        print("Maximum tasks:", item["max_active_tasks"])
        print("-" * 50)

    if not eligible_staff:
        print("No eligible staff members found.")

finally:
    db.close()
