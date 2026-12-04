
from datetime import time

from sqlalchemy import select

from app.db.session import SessionLocal
from app.core.security import hash_password
from app.models.user import User
from app.models.staff import (
    StaffProfile,
    Skill,
    StaffSkill,
    StaffAvailability,
)


STAFF_DATA = [
    {
        "name": "Rahul Sharma",
        "email": "rahul.staff@civicflow.edu",
        "employee_code": "EMP001",
        "department": "Maintenance",
        "designation": "Plumbing Technician",
        "skills": {
            "Plumbing": 5,
            "Pipe Repair": 5,
            "Drainage Maintenance": 4,
        },
        "max_tasks": 4,
    },
    {
        "name": "Amit Verma",
        "email": "amit.staff@civicflow.edu",
        "employee_code": "EMP002",
        "department": "Electrical",
        "designation": "Electrical Technician",
        "skills": {
            "Electrical Repair": 5,
            "Lighting Maintenance": 5,
            "Fan Repair": 4,
        },
        "max_tasks": 5,
    },
    {
        "name": "Priya Singh",
        "email": "priya.staff@civicflow.edu",
        "employee_code": "EMP003",
        "department": "Housekeeping",
        "designation": "Housekeeping Supervisor",
        "skills": {
            "Cleaning": 5,
            "Waste Management": 5,
            "Sanitation": 4,
        },
        "max_tasks": 6,
    },
    {
        "name": "Vikas Kumar",
        "email": "vikas.staff@civicflow.edu",
        "employee_code": "EMP004",
        "department": "Civil Maintenance",
        "designation": "Carpentry Technician",
        "skills": {
            "Carpentry": 5,
            "Furniture Repair": 5,
            "Door Repair": 4,
            "General Maintenance": 3,
        },
        "max_tasks": 4,
    },
    {
        "name": "Sandeep Gupta",
        "email": "sandeep.staff@civicflow.edu",
        "employee_code": "EMP005",
        "department": "IT Support",
        "designation": "IT Support Technician",
        "skills": {
            "Network Troubleshooting": 5,
            "Computer Repair": 5,
            "Projector Repair": 4,
            "General Maintenance": 2,
        },
        "max_tasks": 5,
    },
]


SKILL_DESCRIPTIONS = {
    "Plumbing": "Water supply and plumbing maintenance",
    "Pipe Repair": "Repairing damaged and leaking pipes",
    "Drainage Maintenance": "Drainage and blocked outlet maintenance",
    "Electrical Repair": "Electrical wiring and equipment repairs",
    "Lighting Maintenance": "Campus lighting maintenance",
    "Fan Repair": "Repairing and maintaining fans",
    "Cleaning": "Campus cleaning operations",
    "Waste Management": "Waste collection and disposal",
    "Sanitation": "Washroom and sanitation maintenance",
    "Carpentry": "Woodwork and carpentry repairs",
    "Furniture Repair": "Repairing desks, chairs and furniture",
    "Door Repair": "Repairing doors and door fittings",
    "General Maintenance": "General campus maintenance",
    "Network Troubleshooting": "Wi-Fi and network troubleshooting",
    "Computer Repair": "Computer hardware and software support",
    "Projector Repair": "Classroom projector maintenance",
}


def seed_staff():
    db = SessionLocal()

    try:
        for staff_data in STAFF_DATA:
            existing_user = db.scalar(
                select(User).where(User.email == staff_data["email"])
            )

            if existing_user:
                print(f"Already exists: {staff_data['email']}")
                continue

            user = User(
                full_name=staff_data["name"],
                email=staff_data["email"],
                password_hash=hash_password("ChangeMe@123"),
                role="staff",
                is_active=True,
            )
            db.add(user)
            db.flush()

            profile = StaffProfile(
                user_id=user.id,
                employee_code=staff_data["employee_code"],
                department=staff_data["department"],
                designation=staff_data["designation"],
                is_on_duty=True,
                max_active_tasks=staff_data["max_tasks"],
            )
            db.add(profile)
            db.flush()

            for skill_name, proficiency in staff_data["skills"].items():
                skill = db.scalar(
                    select(Skill).where(Skill.name == skill_name)
                )

                if not skill:
                    skill = Skill(
                        name=skill_name,
                        description=SKILL_DESCRIPTIONS[skill_name],
                    )
                    db.add(skill)
                    db.flush()

                db.add(
                    StaffSkill(
                        staff_id=profile.id,
                        skill_id=skill.id,
                        proficiency_level=proficiency,
                    )
                )

            # Monday to Saturday, 9 AM to 5 PM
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

            print(f"Created staff: {staff_data['name']}")

        db.commit()
        print("\nWorkforce seeding completed successfully!")

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


if __name__ == "__main__":
    seed_staff()
