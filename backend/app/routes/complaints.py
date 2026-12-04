from fastapi import APIRouter
from pydantic import BaseModel
from datetime import datetime
from uuid import uuid4
from fastapi import APIRouter, HTTPException
from typing import Literal

from app.database.connection import get_connection

router = APIRouter(prefix="/complaints", tags=["Complaints"])


class ComplaintCreate(BaseModel):
    title: str
    description: str
    category: str
    location: str

class ComplaintStatusUpdate(BaseModel):
    status: Literal[
        "Submitted",
        "Under Review",
        "In Progress",
        "Resolved",
        "Rejected"
    ]


@router.post("/")
def create_complaint(data: ComplaintCreate):

    complaint = {
        "id": str(uuid4()),
        "title": data.title,
        "description": data.description,
        "category": data.category,
        "location": data.location,
        "status": "Submitted",
        "created_at": datetime.now().isoformat()
    }

    connection = get_connection()

    try:
        connection.execute("""
            INSERT INTO complaints
            (id, title, description, category, location, status, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, tuple(complaint.values()))

        connection.commit()

    finally:
        connection.close()

    return {
        "message": "Complaint submitted successfully",
        "complaint": complaint
    }


@router.get("/")
def get_complaints():

    connection = get_connection()

    try:
        rows = connection.execute(
            "SELECT * FROM complaints ORDER BY created_at DESC"
        ).fetchall()

        return [dict(row) for row in rows]

    finally:
        connection.close()



@router.patch("/{complaint_id}/status")
def update_complaint_status(
    complaint_id: str,
    data: ComplaintStatusUpdate
):
    connection = get_connection()

    try:
        cursor = connection.execute(
            """
            UPDATE complaints
            SET status = ?
            WHERE id = ?
            """,
            (data.status, complaint_id)
        )

        connection.commit()

        if cursor.rowcount == 0:
            raise HTTPException(
                status_code=404,
                detail="Complaint not found"
            )

        return {
            "message": "Complaint status updated successfully",
            "complaint_id": complaint_id,
            "new_status": data.status
        }

    finally:
        connection.close()