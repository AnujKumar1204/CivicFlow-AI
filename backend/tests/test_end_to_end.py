"""
End-to-end check of the integrated pipeline against a running database.

    cd backend
    python -m pytest tests/test_end_to_end.py -s      (or: python tests/test_end_to_end.py)

Needs: migrations applied and seed_demo.py run. Creates real complaints
(clearly titled "[TEST]") - run it on a demo database, not real data.
"""
import io
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("AGENT_MONITOR_INTERVAL_SECONDS", "0")  # no background loop during the test

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

PNG = (b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89"
       b"\x00\x00\x00\rIDATx\x9cc\xf8\xcf\xc0\xf0\x1f\x00\x05\x00\x01\xff\x89\x99=\x1d\x00\x00\x00\x00IEND\xaeB`\x82")


def login(client, email, password):
    r = client.post("/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def building(client, headers, code):
    return next(l for l in client.get("/campus/locations", headers=headers).json() if l["building_code"] == code)


def close_previous_test_data():
    """Close incidents left open by earlier runs of this test so they don't count as duplicates."""
    from app.db.session import SessionLocal
    from app.models.incident import Incident
    from app.models.task import MaintenanceTask, TaskAssignment

    db = SessionLocal()
    try:
        ids = [i for (i,) in db.query(Incident.id).filter(Incident.title.like("[TEST%"),
                                                           Incident.status.notin_(["resolved", "closed"]))]
        if ids:
            task_ids = [t for (t,) in db.query(MaintenanceTask.id).filter(MaintenanceTask.incident_id.in_(ids))]
            db.query(TaskAssignment).filter(TaskAssignment.task_id.in_(task_ids)).update(
                {TaskAssignment.is_current: False}, synchronize_session=False)
            db.query(MaintenanceTask).filter(MaintenanceTask.id.in_(task_ids)).update(
                {MaintenanceTask.status: "cancelled"}, synchronize_session=False)
            db.query(Incident).filter(Incident.id.in_(ids)).update({Incident.status: "closed"}, synchronize_session=False)
            db.commit()
    finally:
        db.close()


def test_full_flow():
    close_previous_test_data()
    with TestClient(app) as client:
        stamp = time.strftime("%H%M%S")
        student = login(client, "student@civicflow.edu", "Student@123")
        other = login(client, "diya@civicflow.edu", "Student@123")
        admin = login(client, "admin@civicflow.edu", "Admin@12345")
        ab1 = building(client, student, "AB1")

        # 1. new complaint -> classified, new incident, task, assigned
        r = client.post("/complaints", headers=student, data={
            "title": f"[TEST {stamp}] Sparking switchboard",
            "description": "The switchboard in room 101 is sparking and the lights keep going off.",
            "location_id": ab1["id"],
        })
        assert r.status_code == 201, r.text
        first = r.json()
        print("\n1.", first["category"], first["ai_category_confidence"], first["priority"],
              first["duplicate"]["decision"], first["assigned_worker"])
        for step in first["agent_trace"]:
            print("   -", step["node"], ":", step["summary"])
        assert first["category"] == "Electrical"
        assert first["duplicate"]["decision"] == "new"
        assert first["assigned_worker"] is not None

        # 2. same problem from another student -> linked, no second task
        r = client.post("/complaints", headers=other, data={
            "title": f"[TEST {stamp}] Switchboard sparks in room 101",
            "description": "Sparks are coming out of the switch board in room 101, lights going off.",
            "location_id": ab1["id"],
        })
        second = r.json()
        print("2.", second["duplicate"], "reports:", second["report_count"])
        assert second["incident_id"] == first["incident_id"] or second["duplicate"]["decision"] == "review"

        # 3. find the assignment as staff, decline it -> agent reassigns
        tasks = client.get("/tasks/all", headers=admin).json()["tasks"]
        task = next(t for t in tasks if t["incident_id"] == first["incident_id"])
        staff_email = {"Amit Verma": "electrical1@civicflow.edu", "Sunil Kumar": "electrical2@civicflow.edu"}[task["staff_name"]]
        declined_by = task["staff_name"]
        staff = login(client, staff_email, "Staff@12345")
        mine = next(t for t in client.get("/staff/my-tasks", headers=staff).json()["tasks"] if t["task_id"] == task["task_id"])
        r = client.post(f"/staff/assignments/{mine['assignment_id']}/reject", headers=staff, json={"reason": "On another emergency"})
        print("3.", r.json()["message"])
        assert r.status_code == 200

        task = next(t for t in client.get("/tasks/all", headers=admin).json()["tasks"] if t["task_id"] == task["task_id"])
        if not task["staff_name"]:  # second electrician off shift: admin assigns manually
            candidates = client.get(f"/tasks/{task['task_id']}/candidates", headers=admin).json()
            pick = next(c for c in candidates if c["matched_skills"] and c["name"] != declined_by)
            client.post(f"/tasks/{task['task_id']}/reassign", headers=admin, json={"staff_id": pick["staff_id"]})
            task = next(t for t in client.get("/tasks/all", headers=admin).json()["tasks"] if t["task_id"] == task["task_id"])
        worker_email = {"Amit Verma": "electrical1@civicflow.edu", "Sunil Kumar": "electrical2@civicflow.edu"}[task["staff_name"]]
        worker = login(client, worker_email, "Staff@12345")
        assignment = task["assignment_id"]

        # 4. accept -> start -> complete with photos
        assert client.post(f"/staff/assignments/{assignment}/accept", headers=worker).status_code == 200
        assert client.post(f"/staff/assignments/{assignment}/start", headers=worker).status_code == 200
        r = client.post(f"/staff/assignments/{assignment}/complete", headers=worker,
                        data={"completion_notes": "Replaced the burnt switchboard and tested all points."})
        assert r.status_code == 400  # no after photo
        r = client.post(f"/staff/assignments/{assignment}/complete", headers=worker,
                        data={"completion_notes": "Replaced the burnt switchboard and tested all points."},
                        files={"after_image": ("after.png", io.BytesIO(PNG), "image/png")})
        assert r.status_code == 200, r.text

        # 5. admin verifies -> incident resolved, students notified
        r = client.post(f"/tasks/{task['task_id']}/verify-completion", headers=admin)
        assert r.status_code == 200, r.text
        mine = client.get(f"/complaints/{first['id']}", headers=student).json()
        print("5.", mine["status"], mine["incident_status"])
        assert mine["incident_status"] == "resolved"
        notes = client.get("/notifications", headers=student).json()["items"]
        assert any(n["title"] == "Resolved" for n in notes)
        print("   student notifications:", [n["title"] for n in notes[:5]])


if __name__ == "__main__":
    test_full_flow()
    print("\nEND-TO-END OK")
