import uuid
from datetime import datetime
from sqlalchemy import ForeignKey, Boolean, DateTime, Integer, Enum as SAEnum, func, UniqueConstraint, Index
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID as PG_UUID, JSONB
from app.core.database import Base
from app.models.mixins import UUIDMixin, TimestampMixin
from app.models.enums import AssessmentFormat


class SchoolProgram(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "school_programs"
    __table_args__ = (
        UniqueConstraint("school_fk", "program_fk", name="uq_school_program"),
    )

    school_fk: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("schools.id", ondelete="CASCADE"),
        nullable=False
    )
    program_fk: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("programs.id", ondelete="CASCADE"),
        nullable=False
    )
    # Soft delete only — never hard delete a SchoolProgram that has assessment results.
    # Deleting would orphan AssessmentResult rows and break historical reporting.
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    school: Mapped["School"] = relationship("School", back_populates="school_programs")
    program: Mapped["Program"] = relationship("Program", back_populates="school_programs")
    configs: Mapped[list["SchoolProgramConfig"]] = relationship(
        "SchoolProgramConfig",
        back_populates="school_program",
        cascade="all, delete"
    )
    assessment_results: Mapped[list["AssessmentResult"]] = relationship(
        "AssessmentResult",
        back_populates="school_program"
    )


class SchoolProgramConfig(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "school_program_configs"
    __table_args__ = (
        Index("ix_school_program_config_active", "school_program_fk", "is_active"),
    )

    school_program_fk: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("school_programs.id", ondelete="CASCADE"),
        nullable=False
    )
    assessment_format: Mapped[AssessmentFormat] = mapped_column(
        SAEnum(AssessmentFormat),
        nullable=False
    )
    # Stores format-specific config — shape enforced per format type:
    # NUMERIC:   { "min": 0, "max": 100 }
    # RUBRIC:    { "criteria": ["Critical Thinking", "Exam"], "max_points_per_criteria": 5 }
    # PASS_FAIL: null
    format_metadata: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    activated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )
    deactivated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    school_program: Mapped["SchoolProgram"] = relationship("SchoolProgram", back_populates="configs")
    assessment_results: Mapped[list["AssessmentResult"]] = relationship(
        "AssessmentResult",
        back_populates="config"
    )


class AssessmentResult(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "assessment_results"
    __table_args__ = (
        Index("ix_assessment_result_program_date", "school_program_fk", "created_at"),
        Index("ix_assessment_result_student_program", "student_fk", "school_program_fk"),
    )

    student_fk: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("students.id"),
        nullable=False
    )
    teacher_fk: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("teachers.id"),
        nullable=False
    )
    school_program_fk: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        # No ondelete — DB will block deletion of a SchoolProgram that has results.
        # Use is_active=False to unenroll a school from a program instead.
        ForeignKey("school_programs.id"),
        nullable=False
    )
    # Critical for historical integrity — links to the exact config version
    # that was active when this result was recorded. Even if the school later
    # changes its format, this result remains interpretable in its original context.
    school_program_config_fk: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        # No ondelete — DB will block deletion of a SchoolProgramConfig that has results.
        # Configs are versioned and deactivated, never deleted.
        ForeignKey("school_program_configs.id"),
        nullable=False
    )
    # Polymorphic result storage — shape varies by format:
    # NUMERIC:   { "score": 92 }
    # PASS_FAIL: { "passed": true }
    # RUBRIC:    { "scores": { "Critical Thinking": 4, "Exam": 5 } }
    raw_result: Mapped[dict] = mapped_column(JSONB, nullable=False)

    student: Mapped["Student"] = relationship("Student", back_populates="assessment_results")
    teacher: Mapped["Teacher"] = relationship("Teacher", back_populates="assessment_results")
    school_program: Mapped["SchoolProgram"] = relationship("SchoolProgram", back_populates="assessment_results")
    config: Mapped["SchoolProgramConfig"] = relationship("SchoolProgramConfig", back_populates="assessment_results")
