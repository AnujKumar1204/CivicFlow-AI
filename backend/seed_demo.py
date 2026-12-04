"""
Load demo data: campus buildings, skills for all 12 categories, staff with
shifts and base locations, one admin and a few students.

Safe to run more than once - existing records (matched by email / code / name)
are left alone.

    python seed_demo.py

All accounts are DEMO accounts. Change the passwords before any real use.
Building coordinates are approximate positions around the campus centre used
in the ML team's sample data (27.6050, 77.5950); adjust them to the real campus.
"""
from datetime import time

from geoalchemy2.elements import WKTElement
from sqlalchemy import select

from app.core.security import hash_password
from app.db.session import SessionLocal
from app.ml.categories import CATEGORIES
from app.models.location import CampusLocation
from app.models.staff import Skill, StaffAvailability, StaffProfile, StaffSkill
from app.models.user import User

ADMIN = ("Campus Administrator", "admin@civicflow.edu", "Admin@12345")
STUDENT_PASSWORD = "Student@123"
STAFF_PASSWORD = "Staff@12345"

STUDENTS = [
    ("Aarav Sharma", "student@civicflow.edu"),
    ("Diya Patel", "diya@civicflow.edu"),
    ("Kabir Singh", "kabir@civicflow.edu"),
]

# code, name, lat, lng, description
LOCATIONS = [
    ("AB1", "Academic Block 1", 27.6050, 77.5950, "Lecture halls and faculty offices"),
    ("AB2", "Academic Block 2", 27.6058, 77.5962, "Classrooms and seminar rooms"),
    ("AB3", "Academic Block 3", 27.6042, 77.5966, "Engineering labs"),
    ("LIB", "Central Library", 27.6063, 77.5946, "Reading halls and digital library"),
    ("CSL", "Computer Centre", 27.6046, 77.5939, "Computer labs and server room"),
    ("ADM", "Administrative Block", 27.6037, 77.5952, "Accounts, registrar and admissions"),
    ("BH1", "Boys Hostel 1", 27.6075, 77.5930, "Boys residence"),
    ("BH2", "Boys Hostel 2", 27.6080, 77.5944, "Boys residence"),
    ("GH1", "Girls Hostel 1", 27.6028, 77.5928, "Girls residence"),
    ("MESS", "Central Mess", 27.6068, 77.5958, "Dining hall and kitchen"),
    ("SPT", "Sports Complex", 27.6030, 77.5975, "Ground, courts and gym"),
    ("MED", "Health Centre", 27.6055, 77.5925, "Campus dispensary"),
    ("GATE", "Main Gate", 27.6018, 77.5948, "Main entrance and security post"),
    ("PARK", "Parking Area", 27.6022, 77.5935, "Vehicle and bus parking"),
]

ALL_DAYS = range(7)
ON_CALL = (time(0, 0), time(23, 59, 59))   # first worker in each department: always on shift
DAY_SHIFT = (time(8, 0), time(20, 0))

# name, email, code, department, designation, base building, {skill: proficiency}, max tasks
STAFF = [
    ("Priya Singh", "housekeeping1@civicflow.edu", "HK01", "Housekeeping", "Housekeeping Supervisor", "AB1",
     {"cleaning": 5, "sanitation": 5, "waste management": 4}, 6),
    ("Ramesh Yadav", "housekeeping2@civicflow.edu", "HK02", "Housekeeping", "Cleaner", "BH1",
     {"cleaning": 4, "waste management": 4}, 5),
    ("Amit Verma", "electrical1@civicflow.edu", "EL01", "Electrical", "Electrical Technician", "AB2",
     {"electrical repair": 5, "lighting maintenance": 5}, 4),
    ("Sunil Kumar", "electrical2@civicflow.edu", "EL02", "Electrical", "Electrician", "BH2",
     {"electrical repair": 4, "lighting maintenance": 4}, 4),
    ("Rahul Sharma", "plumbing1@civicflow.edu", "PL01", "Plumbing", "Plumbing Technician", "GH1",
     {"plumbing": 5, "pipe repair": 5, "drainage maintenance": 4}, 4),
    ("Mahesh Patil", "plumbing2@civicflow.edu", "PL02", "Plumbing", "Plumber", "MESS",
     {"plumbing": 4, "pipe repair": 4}, 4),
    ("Harish Chand", "civil1@civicflow.edu", "CV01", "Civil Works", "Civil Supervisor", "AB3",
     {"civil repair": 5, "masonry": 4, "general maintenance": 3}, 3),
    ("Vikas Kumar", "carpentry1@civicflow.edu", "CP01", "Carpentry", "Carpentry Technician", "AB1",
     {"carpentry": 5, "furniture repair": 5, "general maintenance": 3}, 4),
    ("Sandeep Gupta", "it1@civicflow.edu", "IT01", "IT Support", "IT Support Technician", "CSL",
     {"network troubleshooting": 5, "computer repair": 5}, 5),
    ("Neha Joshi", "it2@civicflow.edu", "IT02", "IT Support", "Network Engineer", "LIB",
     {"network troubleshooting": 5, "computer repair": 3}, 5),
    ("Meena Iyer", "admin.office@civicflow.edu", "AD01", "Administration", "Office Coordinator", "ADM",
     {"administrative support": 5}, 6),
    ("Gopal Das", "hostel1@civicflow.edu", "HO01", "Hostel Office", "Hostel Caretaker", "BH2",
     {"hostel maintenance": 5, "general maintenance": 3}, 5),
    ("Kamla Devi", "mess1@civicflow.edu", "MS01", "Mess Services", "Mess Supervisor", "MESS",
     {"mess supervision": 5, "food safety": 4}, 5),
    ("Balwinder Singh", "security1@civicflow.edu", "SC01", "Security", "Security Officer", "GATE",
     {"security patrol": 5, "fire safety": 4, "cctv maintenance": 3}, 5),
    ("Ajay Thakur", "security2@civicflow.edu", "SC02", "Security", "Security Guard", "BH1",
     {"security patrol": 4, "fire safety": 3}, 5),
    ("Dinesh Rawat", "transport1@civicflow.edu", "TR01", "Transport", "Transport Coordinator", "PARK",
     {"transport coordination": 5, "parking management": 4}, 5),
    ("Mohan Lal", "maintenance1@civicflow.edu", "GM01", "General Maintenance", "Maintenance Worker", "ADM",
     {"general maintenance": 4}, 5),
]


def get_or_create_user(db, name, email, password, role):
    user = db.scalar(select(User).where(User.email == email))
    if user:
        return user, False
    user = User(full_name=name, email=email, password_hash=hash_password(password), role=role, is_active=True)
    db.add(user)
    db.flush()
    return user, True


def main():
    db = SessionLocal()
    try:
        # buildings
        locations = {}
        for code, name, lat, lng, desc in LOCATIONS:
            loc = db.scalar(select(CampusLocation).where(CampusLocation.building_code == code))
            if not loc:
                loc = CampusLocation(name=name, building_code=code, description=desc,
                                     coordinates=WKTElement(f"POINT({lng} {lat})", srid=4326))
                db.add(loc)
            locations[code] = (lat, lng)
        db.flush()

        # skills (every skill referenced by any category)
        skills = {}
        all_skill_names = {s for info in CATEGORIES.values() for s in info["skills"]}
        for name in sorted(all_skill_names):
            skill = db.scalar(select(Skill).where(Skill.name == name))
            if not skill:
                skill = Skill(name=name, description=f"Qualifies for: " + ", ".join(
                    c for c, info in CATEGORIES.items() if name in info["skills"]))
                db.add(skill)
                db.flush()
            skills[name] = skill

        # accounts
        get_or_create_user(db, *ADMIN, "admin")
        for name, email in STUDENTS:
            get_or_create_user(db, name, email, STUDENT_PASSWORD, "student")

        first_in_department = set()
        for name, email, code, dept, designation, base, staff_skills, max_tasks in STAFF:
            user, created = get_or_create_user(db, name, email, STAFF_PASSWORD, "staff")
            if not created:
                continue
            lat, lng = locations[base]
            profile = StaffProfile(user_id=user.id, employee_code=code, department=dept, designation=designation,
                                   is_on_duty=True, max_active_tasks=max_tasks, base_latitude=lat, base_longitude=lng)
            db.add(profile)
            db.flush()
            for skill_name, level in staff_skills.items():
                db.add(StaffSkill(staff_id=profile.id, skill_id=skills[skill_name].id, proficiency_level=level))
            start, end = ON_CALL if dept not in first_in_department else DAY_SHIFT
            first_in_department.add(dept)
            for day in ALL_DAYS:
                db.add(StaffAvailability(staff_id=profile.id, day_of_week=day, start_time=start, end_time=end,
                                         is_available=True))

        db.commit()
        print("Demo data ready.\n")
        print(f"  Admin    {ADMIN[1]}  /  {ADMIN[2]}")
        print(f"  Student  {STUDENTS[0][1]}  /  {STUDENT_PASSWORD}   (also diya@, kabir@)")
        print(f"  Staff    electrical1@civicflow.edu, plumbing1@..., housekeeping1@..., it1@... /  {STAFF_PASSWORD}")
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    main()
