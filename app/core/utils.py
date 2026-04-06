from fastapi import HTTPException
from app.models.enums import AssessmentFormat


def validate_raw_result(
    raw_result: dict,
    assessment_format: AssessmentFormat,
    format_metadata: dict | None
) -> None:
    """
    Validates that raw_result matches the expected shape for the given format.
    Raises HTTPException 422 if validation fails.
    """
    if assessment_format == AssessmentFormat.NUMERIC:
        if "score" not in raw_result:
            raise HTTPException(status_code=422, detail="NUMERIC result must have a 'score' field.")
        score = raw_result["score"]
        min_val = format_metadata.get("min", 0) if format_metadata else 0
        max_val = format_metadata.get("max", 100) if format_metadata else 100
        if not isinstance(score, (int, float)):
            raise HTTPException(status_code=422, detail="'score' must be a number.")
        if not (min_val <= score <= max_val):
            raise HTTPException(
                status_code=422,
                detail=f"Score {score} is out of range. Must be between {min_val} and {max_val}."
            )

    elif assessment_format == AssessmentFormat.PASS_FAIL:
        if "passed" not in raw_result:
            raise HTTPException(status_code=422, detail="PASS_FAIL result must have a 'passed' boolean field.")
        if not isinstance(raw_result["passed"], bool):
            raise HTTPException(status_code=422, detail="'passed' must be a boolean (true or false).")

    elif assessment_format == AssessmentFormat.RUBRIC:
        if "scores" not in raw_result:
            raise HTTPException(status_code=422, detail="RUBRIC result must have a 'scores' dict.")
        scores = raw_result["scores"]
        if not isinstance(scores, dict):
            raise HTTPException(status_code=422, detail="'scores' must be a dictionary.")
        if format_metadata:
            criteria = format_metadata.get("criteria", [])
            max_points = format_metadata.get("max_points_per_criteria", 5)
            missing = [c for c in criteria if c not in scores]
            if missing:
                raise HTTPException(
                    status_code=422,
                    detail=f"Missing scores for criteria: {missing}"
                )
            for criterion, score in scores.items():
                if not isinstance(score, (int, float)):
                    raise HTTPException(status_code=422, detail=f"Score for '{criterion}' must be a number.")
                if not (0 <= score <= max_points):
                    raise HTTPException(
                        status_code=422,
                        detail=f"Score for '{criterion}' must be between 0 and {max_points}."
                    )


def normalize_result(
    raw_result: dict,
    assessment_format: AssessmentFormat,
    format_metadata: dict | None
) -> float:
    """
    Normalizes any assessment result to a performance index between 0.0 and 1.0.
    Used for district-level reporting and school comparisons.
    """
    if assessment_format == AssessmentFormat.NUMERIC:
        score = raw_result.get("score", 0)
        max_val = format_metadata.get("max", 100) if format_metadata else 100
        return round(score / max_val, 4) if max_val > 0 else 0.0

    elif assessment_format == AssessmentFormat.PASS_FAIL:
        return 1.0 if raw_result.get("passed", False) else 0.0

    elif assessment_format == AssessmentFormat.RUBRIC:
        scores = raw_result.get("scores", {})
        if not scores or not format_metadata:
            return 0.0
        criteria = format_metadata.get("criteria", [])
        max_points = format_metadata.get("max_points_per_criteria", 5)
        num_criteria = len(criteria) if criteria else len(scores)
        max_total = num_criteria * max_points
        total = sum(scores.values())
        return round(total / max_total, 4) if max_total > 0 else 0.0

    return 0.0
