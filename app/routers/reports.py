import uuid
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session, joinedload
from app.core.database import get_db
from app.core.utils import normalize_result
from app.models.assessment import SchoolProgram, SchoolProgramConfig, AssessmentResult
from app.models.organization import Program, School
from app.schemas.reports import (
    DistrictSummaryResponse,
    SchoolComparisonResponse,
    SchoolPerformance,
    SchoolSummary,
)

router = APIRouter(prefix="/api/v1", tags=["Reports"])


def _get_school_performance(
    school_id: uuid.UUID,
    program_id: uuid.UUID,
    db: Session
) -> tuple[list[float], str, str] | None:
    """
    Returns (normalized_scores, school_name, format_name) for a school+program.
    Returns None if school is not enrolled or has no results.
    """
    school_program = db.query(SchoolProgram).filter(
        SchoolProgram.school_fk == school_id,
        SchoolProgram.program_fk == program_id,
    ).first()

    if not school_program:
        return None

    results = (
        db.query(AssessmentResult)
        .options(joinedload(AssessmentResult.config))
        .filter(AssessmentResult.school_program_fk == school_program.id)
        .all()
    )

    if not results:
        return None

    scores = [
        normalize_result(r.raw_result, r.config.assessment_format, r.config.format_metadata)
        for r in results
    ]

    # Use the most recent config's format name for display
    latest_format = results[0].config.assessment_format.value

    school = db.query(School).filter(School.id == school_id).first()
    return scores, school.name, latest_format


@router.get("/reports/district/summary", response_model=DistrictSummaryResponse)
def district_summary(program_id: uuid.UUID, db: Session = Depends(get_db)):
    program = db.query(Program).filter(Program.id == program_id).first()
    if not program:
        raise HTTPException(status_code=404, detail="Program not found.")

    school_programs = db.query(SchoolProgram).filter(
        SchoolProgram.program_fk == program_id,
        SchoolProgram.is_active == True
    ).all()

    if not school_programs:
        raise HTTPException(status_code=404, detail="No schools are enrolled in this program.")

    schools_performance = []
    all_scores = []

    for sp in school_programs:
        results = (
            db.query(AssessmentResult)
            .options(joinedload(AssessmentResult.config))
            .filter(AssessmentResult.school_program_fk == sp.id)
            .all()
        )
        if not results:
            continue

        scores = [
            normalize_result(r.raw_result, r.config.assessment_format, r.config.format_metadata)
            for r in results
        ]
        avg = round(sum(scores) / len(scores), 4)
        all_scores.extend(scores)

        schools_performance.append(SchoolSummary(
            school_name=sp.school.name,
            avg_performance=avg,
            total_students=len(set(r.student_fk for r in results))
        ))

    district_average = round(sum(all_scores) / len(all_scores), 4) if all_scores else 0.0

    return DistrictSummaryResponse(
        program_id=program_id,
        program_name=program.name,
        schools_performance=schools_performance,
        district_average=district_average
    )


@router.get("/reports/district/compare", response_model=SchoolComparisonResponse)
def compare_schools(
    program_id: uuid.UUID,
    school_a: uuid.UUID,
    school_b: uuid.UUID,
    db: Session = Depends(get_db)
):
    program = db.query(Program).filter(Program.id == program_id).first()
    if not program:
        raise HTTPException(status_code=404, detail="Program not found.")

    result_a = _get_school_performance(school_a, program_id, db)
    result_b = _get_school_performance(school_b, program_id, db)

    if not result_a:
        raise HTTPException(status_code=404, detail="School A has no results for this program.")
    if not result_b:
        raise HTTPException(status_code=404, detail="School B has no results for this program.")

    scores_a, name_a, format_a = result_a
    scores_b, name_b, format_b = result_b

    format_warning = None
    if format_a != format_b:
        format_warning = (
            "Schools are using different assessment formats. "
            "Comparison is based on normalized scores and may not reflect equivalent evaluation criteria."
        )

    return SchoolComparisonResponse(
        program_id=program_id,
        program_name=program.name,
        school_a=SchoolPerformance(
            school_name=name_a,
            avg_performance=round(sum(scores_a) / len(scores_a), 4),
            format=format_a,
            total_students=len(scores_a)
        ),
        school_b=SchoolPerformance(
            school_name=name_b,
            avg_performance=round(sum(scores_b) / len(scores_b), 4),
            format=format_b,
            total_students=len(scores_b)
        ),
        format_warning=format_warning
    )
