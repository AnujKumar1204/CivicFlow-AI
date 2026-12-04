"""
CivicFlow agent - LangGraph workflow over the real database.

The graph has the same shape as the ML team's prototype
(ml_original/agentic_ai/agent.py):

    classification -> duplicate_detection -+-> update_duplicate --+
                                           +-> create_incident ---+-> priority_prediction
                                           +-> review (END)            -> task_generation
                                                                       -> workforce_optimization
                                                                       -> notify -> END

Differences from the prototype: every node reads and writes PostgreSQL through
the backend services instead of in-memory lists, the optimizer respects skills,
shifts and capacity, and every node is recorded in a trace that is saved to the
audit log and shown in the UI.

The agent only coordinates. Permissions, status transitions, eligibility rules
and the optimisation constraints are enforced by the backend services it calls.
"""
import operator
from uuid import UUID
from datetime import datetime, timezone
from typing import Annotated, Any, TypedDict

from langchain_core.runnables import RunnableConfig
from langgraph.graph import END, START, StateGraph
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.ml import classifier
from app.ml.categories import canonical_category, category_info
from app.ml.priority import volume_priority
from app.models.audit import AuditLog
from app.models.complaint import Complaint
from app.models.incident import Incident
from app.models.staff import StaffProfile
from app.models.task import MaintenanceTask, TaskAssignment
from app.models.user import User
from app.services.assignment_optimizer import optimize_task_assignments
from app.services.incident_intelligence import match_complaint
from app.services.notifications import notify, notify_admins, notify_incident_reporters, notify_staff
from app.services.priority_prediction import PRIORITY_ORDER, combine_priorities, predict_incident_priority
from app.services.task_generation import generate_task_for_incident

MAX_REJECTIONS = 3  # after this many declines the task waits for an admin


class CivicFlowState(TypedDict, total=False):
    complaint_id: Any
    classification: dict
    duplicate: dict
    incident_id: Any
    priority: dict
    task_id: Any
    allocation: dict
    workflow_status: str
    trace: Annotated[list, operator.add]


def _db(config: RunnableConfig) -> Session:
    return config["configurable"]["db"]


def _step(node: str, summary: str, **data) -> dict:
    return {"trace": [{"node": node, "summary": summary, "data": data or None,
                       "at": datetime.now(timezone.utc).isoformat()}]}


# ---------------------------------------------------------------------------
# 1. CLASSIFICATION (DistilBERT)
# ---------------------------------------------------------------------------
def classification_node(state: CivicFlowState, config: RunnableConfig):
    db = _db(config)
    complaint = db.get(Complaint, state["complaint_id"])
    result = classifier.classify(f"{complaint.title}. {complaint.description}")

    complaint.ai_category = result["category"]
    complaint.ai_category_confidence = result["confidence"]
    student_choice = canonical_category(complaint.category)
    if student_choice:
        complaint.category = student_choice
        complaint.category_source = "student"
        summary = (f"Student chose {student_choice}; model predicted {result['category']} "
                   f"({round(result['confidence'] * 100)}%)")
    else:
        complaint.category = result["category"]
        complaint.category_source = "ai"
        summary = f"{result['category']} ({round(result['confidence'] * 100)}% confidence)"

    return {
        "classification": {**result, "used": complaint.category, "source": complaint.category_source},
        **_step("classification", summary,
                department=category_info(complaint.category)["department"],
                alternatives=result["alternatives"]),
    }


# ---------------------------------------------------------------------------
# 2. DUPLICATE DETECTION (Sentence Transformers + location)
# ---------------------------------------------------------------------------
def duplicate_detection_node(state: CivicFlowState, config: RunnableConfig):
    db = _db(config)
    complaint = db.get(Complaint, state["complaint_id"])
    result = match_complaint(db, complaint)
    incident = result["incident"]
    scores = result["scores"]

    if result["decision"] == "linked":
        summary = (f"Duplicate of an open incident (text similarity {scores['complaint_similarity']}) "
                   f"- linked, no new task")
    elif result["decision"] == "review":
        summary = (f"Possible duplicate (similarity {scores['complaint_similarity']}) - "
                   f"sent to admin review, not merged")
    else:
        summary = ("No matching open incident - new incident"
                   if not scores else
                   f"Closest incident only {scores['complaint_similarity']} similar - new incident")

    return {
        "duplicate": {"decision": result["decision"], "scores": scores,
                      "candidates_checked": result["candidates_checked"]},
        "incident_id": incident.id if incident else None,
        **_step("duplicate_detection", summary, scores=scores,
                candidates_checked=result["candidates_checked"]),
    }


def route_after_duplicate_detection(state: CivicFlowState):
    return {"linked": "update_duplicate", "new": "create_incident", "review": "review"}[state["duplicate"]["decision"]]


def update_duplicate_node(state: CivicFlowState, config: RunnableConfig):
    db = _db(config)
    db.flush()
    count = db.query(func.count(Complaint.id)).filter(Complaint.incident_id == state["incident_id"]).scalar()
    return {"workflow_status": "DUPLICATE_UPDATED",
            **_step("update_duplicate", f"Incident now has {count} student reports")}


def create_incident_node(state: CivicFlowState, config: RunnableConfig):
    db = _db(config)
    incident = db.get(Incident, state["incident_id"])
    return {"workflow_status": "NEW_INCIDENT_CREATED",
            **_step("create_incident", f"Created incident for {incident.category}")}


def review_node(state: CivicFlowState, config: RunnableConfig):
    db = _db(config)
    complaint = db.get(Complaint, state["complaint_id"])
    notify_admins(db, "Duplicate review needed",
                  f'"{complaint.title}" may describe an existing incident. Please review it.', "duplicate_review")
    return {"workflow_status": "AWAITING_REVIEW",
            **_step("review", "Waiting for an administrator to confirm or reject the match")}


# ---------------------------------------------------------------------------
# 3. PRIORITY (safety rules + ML report-volume ranking)
# ---------------------------------------------------------------------------
def active_report_counts(db: Session) -> dict:
    return dict(
        db.query(Complaint.incident_id, func.count(Complaint.id))
        .join(Incident, Incident.id == Complaint.incident_id)
        .filter(Incident.status.notin_(["resolved", "closed"]))
        .group_by(Complaint.incident_id)
        .all()
    )


def reprioritize_incident(db: Session, incident: Incident) -> dict:
    """Recalculate priority; only ever raises it, and never touches an admin override."""
    db.flush()  # The newly linked report must be included in the count.
    rules = predict_incident_priority(incident.title, incident.description, incident.category)
    combined = combine_priorities(rules, volume_priority(incident.id, active_report_counts(db)))
    new = combined["predicted_priority"]
    changed = False
    if not incident.priority_overridden and PRIORITY_ORDER.index(new) > PRIORITY_ORDER.index(incident.priority):
        incident.priority = new
        incident.ai_predicted_priority = new
        incident.ai_priority_reason = combined["reason"]
        changed = True
        # tighten the deadline of an open task
        from app.services.task_generation import PRIORITY_SLA_HOURS
        from datetime import timedelta
        for task in db.query(MaintenanceTask).filter(
            MaintenanceTask.incident_id == incident.id,
            MaintenanceTask.status.notin_(["completed", "cancelled"]),
        ):
            task.priority = new
            if task.created_at:
                task.due_at = task.created_at + timedelta(hours=PRIORITY_SLA_HOURS[new])
    return {**combined, "final": incident.priority, "changed": changed}


def priority_prediction_node(state: CivicFlowState, config: RunnableConfig):
    db = _db(config)
    incident = db.get(Incident, state["incident_id"])
    result = reprioritize_incident(db, incident)
    complaint = db.get(Complaint, state["complaint_id"])
    if incident.status in ("acknowledged", "in_progress"):
        complaint.status = {"acknowledged": "assigned", "in_progress": "in_progress"}[incident.status]
    note = " (set by admin, kept)" if incident.priority_overridden else ""
    return {"priority": result,
            **_step("priority_prediction", f"Priority {incident.priority}{note}", reason=incident.ai_priority_reason)}


# ---------------------------------------------------------------------------
# 4. TASK GENERATION
# ---------------------------------------------------------------------------
def task_generation_node(state: CivicFlowState, config: RunnableConfig):
    db = _db(config)
    task, created = generate_task_for_incident(db, state["incident_id"])
    summary = (f"Maintenance task created, due {task.due_at:%d %b %H:%M}" if created
               else "Incident already has a task - no duplicate task")
    return {"task_id": task.id, **_step("task_generation", summary)}


# ---------------------------------------------------------------------------
# 5. WORKFORCE OPTIMIZATION (OR-Tools) + ASSIGNMENT
# ---------------------------------------------------------------------------
def workforce_optimization_node(state: CivicFlowState, config: RunnableConfig):
    db = _db(config)
    allocation = run_allocation_cycle(db)
    mine = next((a for a in allocation["assigned"] if a["task_id"] == str(state["task_id"])), None)
    if mine:
        summary = f"Assigned to {mine['staff_name']}"
    else:
        task = db.get(MaintenanceTask, state["task_id"])
        current = db.query(TaskAssignment).filter(
            TaskAssignment.task_id == task.id, TaskAssignment.is_current.is_(True)).first()
        summary = ("Task is already being handled" if current else
                   "No eligible worker right now - queued; the agent retries automatically")
    return {"allocation": allocation, "workflow_status": "WORKFORCE_OPTIMIZATION_COMPLETED",
            **_step("workforce_optimization", summary, explanation=mine["explanation"] if mine else None)}


def notify_node(state: CivicFlowState, config: RunnableConfig):
    db = _db(config)
    complaint = db.get(Complaint, state["complaint_id"])
    incident = db.get(Incident, state["incident_id"])
    notify(db, complaint.reporter_id, "Complaint received",
           f'"{complaint.title}" was classified as {complaint.category} with {incident.priority} priority.',
           "complaint_update")
    if incident.priority == "critical":
        notify_admins(db, "Critical incident", f"{incident.title} ({incident.category})", "critical_incident")
    return _step("notify", "Student notified")


def build_workflow():
    workflow = StateGraph(CivicFlowState)
    workflow.add_node("classification", classification_node)
    workflow.add_node("duplicate_detection", duplicate_detection_node)
    workflow.add_node("update_duplicate", update_duplicate_node)
    workflow.add_node("create_incident", create_incident_node)
    workflow.add_node("review", review_node)
    workflow.add_node("priority_prediction", priority_prediction_node)
    workflow.add_node("task_generation", task_generation_node)
    workflow.add_node("workforce_optimization", workforce_optimization_node)
    workflow.add_node("notify", notify_node)

    workflow.add_edge(START, "classification")
    workflow.add_edge("classification", "duplicate_detection")
    workflow.add_conditional_edges(
        "duplicate_detection",
        route_after_duplicate_detection,
        {"update_duplicate": "update_duplicate", "create_incident": "create_incident", "review": "review"},
    )
    workflow.add_edge("review", END)
    workflow.add_edge("update_duplicate", "priority_prediction")
    workflow.add_edge("create_incident", "priority_prediction")
    workflow.add_edge("priority_prediction", "task_generation")
    workflow.add_edge("task_generation", "workforce_optimization")
    workflow.add_edge("workforce_optimization", "notify")
    workflow.add_edge("notify", END)
    return workflow.compile()


_GRAPH = None


def process_new_complaint(db: Session, complaint: Complaint) -> dict:
    """Run the full agent pipeline for a freshly flushed complaint (caller commits)."""
    global _GRAPH
    if _GRAPH is None:
        _GRAPH = build_workflow()
    result = _GRAPH.invoke(
        {"complaint_id": complaint.id, "trace": []},
        config={"configurable": {"db": db}},
    )
    db.add(AuditLog(actor_type="agent", action="agent_pipeline_completed", entity_type="complaint",
                    entity_id=complaint.id, details={"trace": result["trace"],
                                                     "status": result.get("workflow_status")}))
    return result


def continue_after_review(db: Session, complaint: Complaint) -> dict:
    """After an admin resolves a duplicate review, run the rest of the pipeline."""
    global _GRAPH
    state = {"complaint_id": complaint.id, "incident_id": complaint.incident_id, "trace": []}
    config = {"configurable": {"db": db}}
    for node in (priority_prediction_node, task_generation_node, workforce_optimization_node):
        update = node({**state}, config)
        state.update({k: v for k, v in update.items() if k != "trace"})
        state["trace"] += update.get("trace", [])
    db.add(AuditLog(actor_type="agent", action="agent_pipeline_completed", entity_type="complaint",
                    entity_id=complaint.id, details={"trace": state["trace"], "status": "AFTER_REVIEW"}))
    return state


# ---------------------------------------------------------------------------
# Agent tools used by the API and the monitor loop
# ---------------------------------------------------------------------------
def set_complaints_status(db: Session, incident_id, status: str) -> None:
    db.query(Complaint).filter(Complaint.incident_id == incident_id).update(
        {Complaint.status: status}, synchronize_session=False)


def _staff_name(db: Session, staff: StaffProfile) -> str:
    user = db.get(User, staff.user_id)
    return user.full_name if user else "staff member"


def create_assignment(db: Session, task: MaintenanceTask, staff: StaffProfile, *, by: str,
                      explanation: str | None, actor_id=None) -> TaskAssignment:
    assignment = TaskAssignment(task_id=task.id, staff_id=staff.id, assignment_status="assigned", is_current=True)
    db.add(assignment)
    task.status = "assigned"
    db.flush()

    incident = db.get(Incident, task.incident_id)
    if incident.status in ("open", "under_review"):
        incident.status = "acknowledged"
    set_complaints_status(db, incident.id, "assigned")

    name = _staff_name(db, staff)
    db.add(AuditLog(actor_id=actor_id, actor_type="agent" if by == "agent" else "user",
                    action="task_assignment_approved" if by == "admin" else "agent_task_assigned",
                    entity_type="maintenance_task", entity_id=task.id,
                    details={"staff_id": str(staff.id), "staff_name": name,
                             "assignment_id": str(assignment.id), "explanation": explanation,
                             "assigned_by": by}))
    notify_staff(db, staff.id, "New task assigned",
                 f"{task.title} ({task.priority} priority). Please accept or decline.", "task_assigned", task.id)
    notify_incident_reporters(db, incident.id, "Worker assigned",
                              f'{name} ({staff.department}) has been assigned to "{incident.title}".')
    return assignment


def run_allocation_cycle(db: Session) -> dict:
    """Optimise every open, unassigned task and create the assignments."""
    db.flush()  # sessions use autoflush=False; make pending changes visible to the queries below
    tasks = (
        db.query(MaintenanceTask)
        .outerjoin(TaskAssignment, (TaskAssignment.task_id == MaintenanceTask.id) & TaskAssignment.is_current.is_(True))
        .filter(TaskAssignment.id.is_(None), MaintenanceTask.status.in_(["open", "pending"]),
                MaintenanceTask.rejection_count < MAX_REJECTIONS)
        .all()
    )
    if not tasks:
        return {"assigned": [], "unassigned": []}

    excluded: dict = {}
    for task_id, staff_id in db.query(TaskAssignment.task_id, TaskAssignment.staff_id).filter(
        TaskAssignment.task_id.in_([t.id for t in tasks]), TaskAssignment.assignment_status == "rejected"
    ):
        excluded.setdefault(task_id, set()).add(staff_id)

    result = optimize_task_assignments(db, [t.id for t in tasks], excluded=excluded)
    assigned = []
    for rec in result.get("recommendations", []):
        task = db.get(MaintenanceTask, UUID(rec["task_id"]))
        staff = db.get(StaffProfile, UUID(rec["recommended_staff_id"]))
        create_assignment(db, task, staff, by="agent", explanation=rec["explanation"])
        assigned.append({"task_id": rec["task_id"], "staff_name": _staff_name(db, staff),
                         "explanation": rec["explanation"]})

    for item in result.get("unassigned_tasks", []):
        task_id = UUID(item["task_id"])
        already = db.query(AuditLog.id).filter(
            AuditLog.action == "agent_no_eligible_staff", AuditLog.entity_id == task_id).first()
        if not already:  # log + alert once per task, not on every cycle
            db.add(AuditLog(actor_type="agent", action="agent_no_eligible_staff", entity_type="maintenance_task",
                            entity_id=task_id, details={"reason": item["reason"]}))
            notify_admins(db, "Task waiting for staff", f'{item["title"]}: {item["reason"]}', "unassigned_task")
    return {"assigned": assigned, "unassigned": result.get("unassigned_tasks", [])}


def handle_rejection(db: Session, task: MaintenanceTask) -> dict:
    db.flush()  # sessions use autoflush=False; make pending changes visible to the queries below
    task.rejection_count += 1
    task.status = "open"
    if task.rejection_count >= MAX_REJECTIONS:
        db.add(AuditLog(actor_type="agent", action="agent_escalated_rejections", entity_type="maintenance_task",
                        entity_id=task.id, details={"rejections": task.rejection_count}))
        notify_admins(db, "Manual assignment needed",
                      f"{task.title} was declined {task.rejection_count} times. Please assign it manually.",
                      "escalation", task.id)
        return {"assigned": [], "unassigned": [], "escalated": True}
    return run_allocation_cycle(db)


def on_task_started(db: Session, task: MaintenanceTask) -> None:
    db.flush()  # sessions use autoflush=False; make pending changes visible to the queries below
    incident = db.get(Incident, task.incident_id)
    if incident.status in ("open", "under_review", "acknowledged"):
        incident.status = "in_progress"
    set_complaints_status(db, incident.id, "in_progress")
    notify_incident_reporters(db, incident.id, "Work started", f'Work has started on "{incident.title}".')


def on_completion_submitted(db: Session, task: MaintenanceTask) -> None:
    notify_admins(db, "Completion awaiting verification",
                  f"{task.title} was marked complete. Check the evidence and verify.", "verification", task.id)


def on_completion_verified(db: Session, task: MaintenanceTask) -> None:
    db.flush()  # sessions use autoflush=False; make pending changes visible to the queries below
    incident = db.get(Incident, task.incident_id)
    open_tasks = db.query(func.count(MaintenanceTask.id)).filter(
        MaintenanceTask.incident_id == incident.id,
        MaintenanceTask.status.notin_(["completed", "cancelled"])).scalar()
    if open_tasks == 0:
        incident.status = "resolved"
        set_complaints_status(db, incident.id, "resolved")
        notify_incident_reporters(db, incident.id, "Resolved", f'"{incident.title}" has been fixed. Thank you for reporting!')
    run_allocation_cycle(db)  # the worker has capacity again


def monitor_tick(db: Session) -> list[str]:
    """Background check: escalate overdue tasks once, and retry allocation."""
    events = []
    now = datetime.now(timezone.utc)
    overdue = (
        db.query(MaintenanceTask, Incident)
        .join(Incident, Incident.id == MaintenanceTask.incident_id)
        .filter(MaintenanceTask.due_at < now,
                MaintenanceTask.status.notin_(["completed", "cancelled", "pending_verification"]),
                Incident.escalated.is_(False))
        .all()
    )
    for task, incident in overdue:
        incident.escalated = True
        db.add(AuditLog(actor_type="agent", action="agent_escalated_overdue", entity_type="maintenance_task",
                        entity_id=task.id, details={"due_at": task.due_at.isoformat(), "priority": task.priority}))
        notify_admins(db, "Overdue task", f"{task.title} ({task.priority}) passed its deadline.", "escalation", task.id)
        events.append(f"escalated {task.title}")
    allocation = run_allocation_cycle(db)
    if allocation["assigned"]:
        events.append(f"assigned {len(allocation['assigned'])} task(s)")
    return events
