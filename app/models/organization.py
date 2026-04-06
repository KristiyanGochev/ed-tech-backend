import uuid
from sqlalchemy import String, Text, ForeignKey, Boolean, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from app.core.database import Base
from app.models.mixins import UUIDMixin, TimestampMixin


class District(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "districts"

    name: Mapped[str] = mapped_column(String(255), nullable=False)

    schools: Mapped[list["School"]] = relationship(
        "School",
        back_populates="district",
        cascade="all, delete"
    )
    programs: Mapped[list["Program"]] = relationship(
        "Program",
        back_populates="district",
        cascade="all, delete"
    )


class School(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "schools"

    district_fk: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("districts.id", ondelete="CASCADE"),
        nullable=False
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    district: Mapped["District"] = relationship("District", back_populates="schools")
    school_programs: Mapped[list["SchoolProgram"]] = relationship(
        "SchoolProgram",
        back_populates="school",
        cascade="all, delete"
    )
    classrooms: Mapped[list["Classroom"]] = relationship(
        "Classroom",
        back_populates="school",
        cascade="all, delete"
    )
    teacher_mappings: Mapped[list["SchoolTeacherMapping"]] = relationship(
        "SchoolTeacherMapping",
        back_populates="school",
        cascade="all, delete"
    )


class Program(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "programs"

    district_fk: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("districts.id", ondelete="CASCADE"),
        nullable=False
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    district: Mapped["District"] = relationship("District", back_populates="programs")
    school_programs: Mapped[list["SchoolProgram"]] = relationship(
        "SchoolProgram",
        back_populates="program",
        cascade="all, delete"
    )
