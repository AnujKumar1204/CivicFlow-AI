
import uuid
from datetime import datetime, time

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    Time,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class StaffProfile(Base):
    __tablename__ = "staff_profiles"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )

    employee_code: Mapped[str | None] = mapped_column(
        String(50), unique=True, nullable=True
    )

    department: Mapped[str] = mapped_column(
        String(100), nullable=False
    )

    designation: Mapped[str | None] = mapped_column(
        String(100), nullable=True
    )

    is_on_duty: Mapped[bool] = mapped_column(
        Boolean, default=True, nullable=False
    )

    max_active_tasks: Mapped[int] = mapped_column(
        Integer, default=5, nullable=False
    )

    # Where the worker is normally based (used for distance in allocation)
    base_latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    base_longitude: Mapped[float | None] = mapped_column(Float, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )


class Skill(Base):
    __tablename__ = "skills"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )

    name: Mapped[str] = mapped_column(
        String(100), unique=True, nullable=False, index=True
    )

    description: Mapped[str | None] = mapped_column(
        Text, nullable=True
    )


class StaffSkill(Base):
    __tablename__ = "staff_skills"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )

    staff_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("staff_profiles.id", ondelete="CASCADE"),
        nullable=False,
    )

    skill_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("skills.id", ondelete="CASCADE"),
        nullable=False,
    )

    proficiency_level: Mapped[int] = mapped_column(
        Integer, default=3, nullable=False
    )

    __table_args__ = (
        UniqueConstraint(
            "staff_id", "skill_id",
            name="uq_staff_skill"
        ),
    )


class StaffAvailability(Base):
    __tablename__ = "staff_availability"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )

    staff_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("staff_profiles.id", ondelete="CASCADE"),
        nullable=False,
    )

    # Monday = 0, Sunday = 6
    day_of_week: Mapped[int] = mapped_column(
        Integer, nullable=False
    )

    start_time: Mapped[time] = mapped_column(
        Time, nullable=False
    )

    end_time: Mapped[time] = mapped_column(
        Time, nullable=False
    )

    is_available: Mapped[bool] = mapped_column(
        Boolean, default=True, nullable=False
    )

    __table_args__ = (
        UniqueConstraint(
            "staff_id", "day_of_week",
            name="uq_staff_availability_day"
        ),
    )
