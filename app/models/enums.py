import enum


class AssessmentFormat(str, enum.Enum):
    NUMERIC = "NUMERIC"
    RUBRIC = "RUBRIC"
    PASS_FAIL = "PASS_FAIL"
