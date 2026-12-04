# from datetime import datetime
# import uuid

# from sqlalchemy import String, Text, DateTime, ForeignKey, Uuid, func
# from sqlalchemy.orm import Mapped, mapped_column

# from app.db.base import Base


# class Incident(Base):
#     __tablename__ = "incidents"

#     id: Mapped[uuid.UUID] = mapped_column(
#         Uuid(as_uuid=True),
#         primary_key=True,
#         default=uuid.uuid4
#     )

#     title: Mapped[str] = mapped_column(String(200))
#     description: Mapped[str] = mapped_column(Text)

#     category: Mapped[str] = mapped_column(String(50))
#     priority: Mapped[str] = mapped_column(
#         String(20), default="medium"
#     )
#     status: Mapped[str] = mapped_column(
#         String(30), default="open"
#     )

#     location_id: Mapped[uuid.UUID] = mapped_column(
#         Uuid(as_uuid=True),
#         ForeignKey("campus_locations.id")
#     )

#     created_at: Mapped[datetime] = mapped_column(
#         DateTime(timezone=True),
#         server_default=func.now()
#     )







from datetime import datetime
import uuid
from typing import Any

from sqlalchemy import Boolean, String, Text, DateTime, ForeignKey, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column
from geoalchemy2 import Geometry

from app.db.base import Base


class Incident(Base):
    __tablename__ = "incidents"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    title: Mapped[str] = mapped_column(
        String(200),
        nullable=False,
    )

    description: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    category: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )

    priority: Mapped[str] = mapped_column(
        String(20),
        default="medium",
        nullable=False,
    )

        # AI-generated priority recommendation.
    ai_predicted_priority: Mapped[str | None] = mapped_column(
        String(20),
        nullable=True,
    )

    # Explanation for the AI priority recommendation.
    ai_priority_reason: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    status: Mapped[str] = mapped_column(
        String(30),
        default="open",
        nullable=False,
    )

    # True once an administrator has set the priority by hand;
    # the agent then never changes it again.
    priority_overridden: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default="false", nullable=False,
    )

    # Set by the agent when a task misses its deadline (escalated once).
    escalated: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default="false", nullable=False,
    )

    # Optional registered campus location.
    location_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("campus_locations.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    # Exact incident location, independent of campus building records.
    coordinates: Mapped[Any | None] = mapped_column(
        Geometry(
            geometry_type="POINT",
            srid=4326,
            spatial_index=True,
        ),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
