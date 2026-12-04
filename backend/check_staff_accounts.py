from app.db.session import SessionLocal
from app.models.user import User
from app.models.staff import StaffProfile

db = SessionLocal()

try:
    results = (
        db.query(StaffProfile, User)
        .join(User, StaffProfile.user_id == User.id)
        .order_by(User.full_name)
        .all()
    )

    print("\n========== STAFF LOGIN ACCOUNTS ==========\n")

    for profile, user in results:
        print(f"Name: {user.full_name}")
        print(f"Email: {user.email}")
        print(f"Role: {user.role}")
        print(f"Active: {user.is_active}")
        print(f"Employee Code: {profile.employee_code}")
        print("-" * 45)

    print(f"\nTotal linked staff accounts: {len(results)}")

finally:
    db.close()
