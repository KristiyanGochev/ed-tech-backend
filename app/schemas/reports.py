import uuid
from pydantic import BaseModel
from app.models.enums import AssessmentFormat


class SchoolPerformance(BaseModel):
    school_name: str
    avg_performance: float
    format: AssessmentFormat
    total_students: int


class SchoolComparisonResponse(BaseModel):
    program_id: uuid.UUID
    program_name: str
    school_a: SchoolPerformance
    school_b: SchoolPerformance
    # Present when schools use different formats — signals the comparison is less precise
    format_warning: str | None = None


class SchoolSummary(BaseModel):
    school_name: str
    avg_performance: float
    total_students: int


class DistrictSummaryResponse(BaseModel):
    program_id: uuid.UUID
    program_name: str
    schools_performance: list[SchoolSummary]
    district_average: float
