
from typing import Literal

from pydantic import BaseModel, Field


ComplaintStatus = Literal[
    "submitted",
    "under_review",
    "assigned",
    "in_progress",
    "resolved",
    "closed",
]


class ComplaintStatusUpdate(BaseModel):
    status: ComplaintStatus

    note: str | None = Field(
        default=None,
        max_length=1000,
    )
