import uuid
from datetime import datetime
from pydantic import BaseModel, model_validator
from app.models.enums import AssessmentFormat


class AssessmentCreate(BaseModel):
    student_id: uuid.UUID
    teacher_id: uuid.UUID
    school_id: uuid.UUID
    program_id: uuid.UUID
    raw_result: dict

    @model_validator(mode="after")
    def validate_raw_result_not_empty(self) -> "AssessmentCreate":
        if not self.raw_result:
            raise ValueError("raw_result cannot be empty.")
        return self


class AssessmentResultResponse(BaseModel):
    id: uuid.UUID
    program_name: str
    school_name: str
    student_first_name: str
    student_last_name: str
    date: datetime
    format: AssessmentFormat
    format_metadata: dict | None
    result: dict
    version: int

    model_config = {"from_attributes": True}
