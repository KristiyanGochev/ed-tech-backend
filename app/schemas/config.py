import uuid
from datetime import datetime
from pydantic import BaseModel, model_validator
from app.models.enums import AssessmentFormat


class ConfigCreate(BaseModel):
    school_id: uuid.UUID
    program_id: uuid.UUID
    assessment_format: AssessmentFormat
    format_metadata: dict | None = None

    @model_validator(mode="after")
    def validate_format_metadata(self) -> "ConfigCreate":
        fmt = self.assessment_format
        meta = self.format_metadata

        if fmt == AssessmentFormat.NUMERIC:
            if not meta or "max" not in meta:
                raise ValueError("NUMERIC format requires format_metadata with 'max' field.")
            if not isinstance(meta["max"], (int, float)) or meta["max"] <= 0:
                raise ValueError("'max' must be a positive number.")
            # Default min to 0 if not provided
            if "min" not in meta:
                self.format_metadata["min"] = 0

        elif fmt == AssessmentFormat.RUBRIC:
            if not meta or "criteria" not in meta or "max_points_per_criteria" not in meta:
                raise ValueError(
                    "RUBRIC format requires format_metadata with 'criteria' list "
                    "and 'max_points_per_criteria'."
                )
            if not isinstance(meta["criteria"], list) or len(meta["criteria"]) == 0:
                raise ValueError("'criteria' must be a non-empty list.")
            if not isinstance(meta["max_points_per_criteria"], (int, float)) or meta["max_points_per_criteria"] <= 0:
                raise ValueError("'max_points_per_criteria' must be a positive number.")

        elif fmt == AssessmentFormat.PASS_FAIL:
            # PASS_FAIL is self-describing — no metadata needed
            self.format_metadata = None

        return self


class ConfigResponse(BaseModel):
    id: uuid.UUID
    school_program_id: uuid.UUID
    assessment_format: AssessmentFormat
    format_metadata: dict | None
    version: int
    is_active: bool
    activated_at: datetime
    deactivated_at: datetime | None

    model_config = {"from_attributes": True}
