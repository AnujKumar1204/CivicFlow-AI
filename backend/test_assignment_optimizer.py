
from app.db.session import SessionLocal
from app.models.task import MaintenanceTask
from app.services.assignment_optimizer import optimize_task_assignments

db = SessionLocal()

try:
    tasks = (
        db.query(MaintenanceTask)
        .filter(
            MaintenanceTask.status.in_(["open", "pending"])
        )
        .order_by(MaintenanceTask.created_at.asc())
        .all()
    )

    if not tasks:
        print("No open maintenance tasks found.")
        raise SystemExit(0)

    task_ids = [task.id for task in tasks]

    print("\nTASKS SENT TO OPTIMIZER")
    print("-" * 50)

    for task in tasks:
        print("Title:", task.title)
        print("Category:", task.category)
        print("Priority:", task.priority)
        print()

    result = optimize_task_assignments(
        db=db,
        task_ids=task_ids,
    )

    print("\nOPTIMIZATION RESULT")
    print("-" * 50)
    print("Status:", result["status"])

    if "solver_status" in result:
        print("Solver:", result["solver_status"])
        print("Objective value:", result["objective_value"])

    print("\nRECOMMENDED ASSIGNMENTS")
    print("-" * 50)

    for recommendation in result.get("recommendations", []):
        print("Task:", recommendation["task_title"])
        print("Category:", recommendation["category"])
        print("Priority:", recommendation["priority"])
        print("Recommended staff ID:", recommendation["recommended_staff_id"])
        print("Department:", recommendation["department"])
        print("Matched skill:", recommendation["matched_skill"])
        print("Proficiency:", recommendation["skill_proficiency"])
        print("Explanation:", recommendation["explanation"])
        print("-" * 50)

    print("\nUNASSIGNED TASKS")
    print("-" * 50)

    for task in result.get("unassigned_tasks", []):
        print("Task:", task["title"])
        print("Reason:", task["reason"])

finally:
    db.close()
