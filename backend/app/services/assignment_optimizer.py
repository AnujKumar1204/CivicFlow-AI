
from collections import defaultdict
from app.models.user import User
from ortools.sat.python import cp_model
from sqlalchemy.orm import Session

from sqlalchemy import func

from app.ml.duplicate import calculate_distance
from app.models.incident import Incident
from app.models.staff import StaffProfile
from app.models.task import MaintenanceTask

from app.services.staff_eligibility import (
    evaluate_staff_for_task,
    get_active_task_count,
)


PRIORITY_WEIGHTS = {
    "critical": 1000,
    "high": 500,
    "medium": 200,
    "low": 50,
}

SKILL_WEIGHT = 20
WORKLOAD_WEIGHT = 10
SOLVER_TIME_LIMIT_SECONDS = 5

# Distance term from the ML team's optimizer (ml_original/combination/Workforce.py):
# cost = distance_in_metres x priority weight. Divided by DISTANCE_SCALE so that
# a few hundred metres matters, but never outweighs skill or priority.
ML_PRIORITY_WEIGHT = {"critical": 3, "high": 3, "medium": 2, "low": 1}
DISTANCE_SCALE = 10


def optimize_task_assignments(
    db: Session,
    task_ids: list,
    excluded: dict | None = None,
) -> dict:
    """
    Recommend assignments for multiple maintenance tasks.

    excluded: {task_id: {staff_id, ...}} - workers who already declined a task.

    This function does not write assignments to the database.
    Admin approval will be handled separately.
    """

    if not task_ids:
        return {
            "status": "no_tasks",
            "recommendations": [],
            "unassigned_tasks": [],
        }

    tasks = (
        db.query(MaintenanceTask)
        .filter(
            MaintenanceTask.id.in_(task_ids),
            MaintenanceTask.status.in_(["open", "pending"]),
        )
        .all()
    )

    if not tasks:
        return {
            "status": "no_eligible_tasks",
            "recommendations": [],
            "unassigned_tasks": [],
        }

    # staff_members = (
    #     db.query(StaffProfile)
    #     # .filter(StaffProfile.is_on_duty.is_(True))
    #     .all()
    # )

    #start

    staff_members = (
        db.query(StaffProfile)
        .join(User, User.id == StaffProfile.user_id)
        .filter(
            User.is_active.is_(True),
            StaffProfile.is_on_duty.is_(True)
        )
        .all()
    )

    #end

    if not staff_members:
        return {
            "status": "no_staff_available",
            "recommendations": [],
            "unassigned_tasks": [
                {
                    "task_id": str(task.id),
                    "title": task.title,
                    "reason": "No staff members are currently on duty.",
                }
                for task in tasks
            ],
        }

    excluded = excluded or {}
    task_locations = {
        task_id: (lat, lng)
        for task_id, lat, lng in db.query(
            MaintenanceTask.id,
            func.ST_Y(Incident.coordinates),
            func.ST_X(Incident.coordinates),
        )
        .join(Incident, Incident.id == MaintenanceTask.incident_id)
        .filter(MaintenanceTask.id.in_([task.id for task in tasks]))
        .all()
    }

    def distance_to(task, staff):
        lat, lng = task_locations.get(task.id, (None, None))
        if None in (lat, lng, staff.base_latitude, staff.base_longitude):
            return None
        return calculate_distance(staff.base_latitude, staff.base_longitude, lat, lng)

    model = cp_model.CpModel()

    eligible_candidates = {}
    decision_variables = {}
    eligibility_diagnostics = {}

    # Calculate eligibility for every task-staff pair.
    for task in tasks:
        eligible_candidates[task.id] = []
        eligibility_diagnostics[task.id] = []

        for staff in staff_members:
            evaluation = evaluate_staff_for_task(
                db=db,
                staff=staff,
                task_category=task.category,
            )

            eligibility_diagnostics[task.id].append({
                "staff_id": str(staff.id),
                "department": staff.department,
                "designation": staff.designation,
                "eligible": evaluation["eligible"],
                "reasons": evaluation["reasons"],
                "matched_skills": evaluation["matched_skills"],
                "active_tasks": evaluation["active_tasks"],
                "max_active_tasks": evaluation["max_active_tasks"],
                "availability_status": evaluation["availability_status"],
                "next_available_at": evaluation["next_available_at"],
            })

            if staff.id in excluded.get(task.id, set()):
                evaluation = {**evaluation, "eligible": False}
                eligibility_diagnostics[task.id][-1]["eligible"] = False
                eligibility_diagnostics[task.id][-1]["reasons"] = evaluation["reasons"] + [
                    "Declined this task earlier."
                ]

            if evaluation["eligible"]:
                eligible_candidates[task.id].append(
                    (staff, evaluation)
                )

                decision_variables[(task.id, staff.id)] = (
                    model.NewBoolVar(
                        f"assign_{str(task.id)}_{str(staff.id)}"
                    )
                )

    # Each task can be assigned to at most one staff member.
    for task in tasks:
        variables = [
            decision_variables[(task.id, staff.id)]
            for staff, _ in eligible_candidates[task.id]
        ]

        if variables:
            model.Add(sum(variables) <= 1)

    # Respect remaining capacity for every staff member.
    for staff in staff_members:
        active_tasks = get_active_task_count(db, staff.id)
        remaining_capacity = max(
            0,
            staff.max_active_tasks - active_tasks,
        )

        staff_variables = [
            decision_variables[(task.id, staff.id)]
            for task in tasks
            if (task.id, staff.id) in decision_variables
        ]

        if staff_variables:
            model.Add(
                sum(staff_variables) <= remaining_capacity
            )

    # Objective:
    # 1. Prioritize urgent tasks.
    # 2. Prefer stronger skill proficiency.
    # 3. Prefer staff with lower existing workload.
    # 4. Penalize unassigned tasks.
    objective_terms = []
    unassigned_penalty = 10000

    for task in tasks:
        candidates = eligible_candidates[task.id]

        priority_score = PRIORITY_WEIGHTS.get(
            task.priority.lower(),
            100,
        )

        for staff, evaluation in candidates:
            variable = decision_variables[(task.id, staff.id)]

            best_proficiency = max(
                item["proficiency"]
                for item in evaluation["matched_skills"]
            )

            skill_score = best_proficiency * SKILL_WEIGHT

            workload_score = (
                staff.max_active_tasks
                - evaluation["active_tasks"]
            ) * WORKLOAD_WEIGHT

            distance = distance_to(task, staff)
            distance_penalty = (
                round(distance * ML_PRIORITY_WEIGHT.get(task.priority.lower(), 1) / DISTANCE_SCALE)
                if distance is not None
                else 0
            )

            score = (
                priority_score
                + skill_score
                + workload_score
                - distance_penalty
            )

            objective_terms.append(score * variable)

        # Penalize leaving an eligible task unassigned.
        if candidates:
            assigned_variable = sum(
                decision_variables[(task.id, staff.id)]
                for staff, _ in candidates
            )

            unassigned_variable = model.NewBoolVar(
                f"unassigned_{str(task.id)}"
            )

            model.Add(
                assigned_variable + unassigned_variable == 1
            )

            objective_terms.append(
                -unassigned_penalty * unassigned_variable
            )

    model.Maximize(sum(objective_terms))

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = (
        SOLVER_TIME_LIMIT_SECONDS
    )
    solver.parameters.num_search_workers = 8

    status = solver.Solve(model)

    if status not in (
        cp_model.OPTIMAL,
        cp_model.FEASIBLE,
    ):
        return {
            "status": "optimization_failed",
            "recommendations": [],
            "unassigned_tasks": [
                {
                    "task_id": str(task.id),
                    "title": task.title,
                    "reason": "The optimizer could not find a feasible solution.",
                }
                for task in tasks
            ],
        }

    recommendations = []
    unassigned_tasks = []

    for task in tasks:
        assigned_staff = None
        assigned_evaluation = None

        for staff, evaluation in eligible_candidates[task.id]:
            variable = decision_variables[(task.id, staff.id)]

            if solver.Value(variable) == 1:
                assigned_staff = staff
                assigned_evaluation = evaluation
                break

        if assigned_staff is None:
            if not eligible_candidates[task.id]:
                reason = (
                    "No staff member passed skill, availability, "
                    "and workload eligibility checks."
                )
            else:
                reason = (
                    "Eligible staff capacity was allocated "
                    "to other tasks."
                )

            unassigned_tasks.append({
                "task_id": str(task.id),
                "title": task.title,
                "reason": reason,
            })
            continue

        best_skill = max(
            assigned_evaluation["matched_skills"],
            key=lambda item: item["proficiency"],
        )
        distance = distance_to(task, assigned_staff)

        recommendations.append({
            "task_id": str(task.id),
            "task_title": task.title,
            "category": task.category,
            "priority": task.priority,
            "recommended_staff_id": str(assigned_staff.id),
            "department": assigned_staff.department,
            "designation": assigned_staff.designation,
            "matched_skill": best_skill["skill"],
            "skill_proficiency": best_skill["proficiency"],
            "existing_active_tasks": assigned_evaluation["active_tasks"],
            "max_active_tasks": assigned_evaluation["max_active_tasks"],
            "remaining_capacity_before_assignment": (
                assigned_evaluation["max_active_tasks"]
                - assigned_evaluation["active_tasks"]
            ),
            "distance_metres": round(distance) if distance is not None else None,
            "explanation": (
                f"Selected because of {best_skill['skill']} "
                f"(proficiency {best_skill['proficiency']}/5), "
                f"{assigned_evaluation['max_active_tasks'] - assigned_evaluation['active_tasks']} free task slots"
                + (f", {round(distance)} m from the incident" if distance is not None else "")
                + f" and task priority ({task.priority})."
            ),
        })

    return {
        "status": "success",
        "solver_status": solver.StatusName(status),
        "objective_value": solver.ObjectiveValue(),
        "recommendations": recommendations,
        "unassigned_tasks": unassigned_tasks,
        "eligibility_diagnostics": [
            {
                "task_id": str(task.id),
                "task_title": task.title,
                "eligibility_details": eligibility_diagnostics[task.id],
            }
            for task in tasks
        ],
    }
