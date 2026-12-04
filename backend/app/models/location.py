
import uuid

from sqlalchemy import String, Uuid
from sqlalchemy.orm import Mapped, mapped_column
from geoalchemy2 import Geometry

from app.db.base import Base


class CampusLocation(Base):
    __tablename__ = "campus_locations"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4
    )

    name: Mapped[str] = mapped_column(String(150))
    building_code: Mapped[str] = mapped_column(
        String(30), unique=True
    )

    description: Mapped[str | None] = mapped_column(
        String(500), nullable=True
    )

    coordinates = mapped_column(
        Geometry("POINT", srid=4326),
        nullable=True
    )
