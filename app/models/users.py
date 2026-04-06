import uuid
from datetime import datetime
from sqlalchemy import String, ForeignKey, Boolean, DateTime, func, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from app.core.database import Base
from app.models.mixins import UUIDMixin, TimestampMixin


class Teacher(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "teachers"

    first_name: Mapped[str] = mapped_column(String(255), nullable=False)
    last_name: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    school_mappings: Mapped[list["SchoolTeacherMapping"]] = relationship(
        "SchoolTeacherMapping",
        back_populates="teacher",
        cascade="all, delete"
    )
    classroom_mappings: Mapped[list["TeacherClassroomMapping"]] = relationship(
        "TeacherClassroomMapping",
        back_populates="teacher",
        cascade="all, delete"
    )
    assessment_results: Mapped[list["AssessmentResult"]] = relationship(
        "AssessmentResult",
        back_populates="teacher"
    )


class SchoolTeacherMapping(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "school_teacher_mappings"
    __table_args__ = (
        UniqueConstraint("teacher_fk", "school_fk", name="uq_school_teacher"),
    )

    # Child of both Teacher and School — carries both FKs
    teacher_fk: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("teachers.id", ondelete="CASCADE"),
        nullable=False
    )
    school_fk: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("schools.id", ondelete="CASCADE"),
        nullable=False
    )
    # is_active lives here, not on Teacher — a teacher can be active at one school
    # but inactive at another. This tracks the relationship, not the person.
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    teacher: Mapped["Teacher"] = relationship("Teacher", back_populates="school_mappings")
    school: Mapped["School"] = relationship("School", back_populates="teacher_mappings")


class Classroom(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "classrooms"

    school_fk: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("schools.id", ondelete="CASCADE"),
        nullable=False
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(String(500), nullable=True)

    school: Mapped["School"] = relationship("School", back_populates="classrooms")
    teacher_mappings: Mapped[list["TeacherClassroomMapping"]] = relationship(
        "TeacherClassroomMapping",
        back_populates="classroom",
        cascade="all, delete"
    )
    students: Mapped[list["Student"]] = relationship(
        "Student",
        back_populates="classroom",
        cascade="all, delete"
    )


class TeacherClassroomMapping(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "teacher_classroom_mappings"

    # Child of both Teacher and Classroom — carries both FKs
    teacher_fk: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("teachers.id", ondelete="CASCADE"),
        nullable=False
    )
    classroom_fk: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("classrooms.id", ondelete="CASCADE"),
        nullable=False
    )

    teacher: Mapped["Teacher"] = relationship("Teacher", back_populates="classroom_mappings")
    classroom: Mapped["Classroom"] = relationship("Classroom", back_populates="teacher_mappings")


class Student(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "students"

    classroom_fk: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("classrooms.id", ondelete="CASCADE"),
        nullable=False
    )
    first_name: Mapped[str] = mapped_column(String(255), nullable=False)
    last_name: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    enrolled_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )
    left_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    classroom: Mapped["Classroom"] = relationship("Classroom", back_populates="students")
    assessment_results: Mapped[list["AssessmentResult"]] = relationship(
        "AssessmentResult",
        back_populates="student"
    )
