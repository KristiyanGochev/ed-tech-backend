import uuid
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session, joinedload
from app.core.database import get_db
from app.core.utils import validate_raw_result
from app.models.assessment import SchoolProgram, SchoolProgramConfig, AssessmentResult
from app.models.users import Student, Teacher, Classroom
from app.schemas.assessment import AssessmentCreate, AssessmentResultResponse

router = APIRouter(prefix="/api/v1", tags=["Assessments"])


@router.post("/assessments", response_model=AssessmentResultResponse, status_code=201)
def record_assessment(payload: AssessmentCreate, db: Session = Depends(get_db)):
    try:
        # 1. Find the school's enrollment in this program
        school_program = db.query(SchoolProgram).filter(
            SchoolProgram.school_fk == payload.school_id,
            SchoolProgram.program_fk == payload.program_id,
            SchoolProgram.is_active == True
        ).first()

        if not school_program:
            raise HTTPException(status_code=404, detail="School is not enrolled in this program.")

        # 2. Get the currently active assessment format config
        active_config = db.query(SchoolProgramConfig).filter(
            SchoolProgramConfig.school_program_fk == school_program.id,
            SchoolProgramConfig.is_active == True
        ).first()

        if not active_config:
            raise HTTPException(
                status_code=404,
                detail="No active assessment format configured for this school and program."
            )

        # 3. Validate raw_result matches the active format rules
        validate_raw_result(payload.raw_result, active_config.assessment_format, active_config.format_metadata)

        # 4. Verify student exists and belongs to this school
        student = db.query(Student).join(Classroom).filter(
            Student.id == payload.student_id,
            Student.is_active == True,
            Classroom.school_fk == payload.school_id
        ).first()

        if not student:
            raise HTTPException(status_code=404, detail="Student not found in this school.")

        # 5. Verify teacher exists
        teacher = db.query(Teacher).filter(Teacher.id == payload.teacher_id).first()
        if not teacher:
            raise HTTPException(status_code=404, detail="Teacher not found.")

        # 6. Record the result — linked to the exact config version active right now
        result = AssessmentResult(
            student_fk=payload.student_id,
            teacher_fk=payload.teacher_id,
            school_program_fk=school_program.id,
            school_program_config_fk=active_config.id,
            raw_result=payload.raw_result
        )
        db.add(result)
        db.commit()
        db.refresh(result)

        return AssessmentResultResponse(
            id=result.id,
            program_name=school_program.program.name,
            school_name=school_program.school.name,
            student_first_name=student.first_name,
            student_last_name=student.last_name,
            date=result.created_at,
            format=active_config.assessment_format,
            format_metadata=active_config.format_metadata,
            result=result.raw_result,
            version=active_config.version
        )

    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/assessments/student/{student_id}", response_model=list[AssessmentResultResponse])
def get_student_assessments(student_id: uuid.UUID, db: Session = Depends(get_db)):
    # Eagerly load all related data in one query to avoid N+1 queries
    results = (
        db.query(AssessmentResult)
        .options(
            joinedload(AssessmentResult.config),
            joinedload(AssessmentResult.school_program).options(
                joinedload(SchoolProgram.program),
                joinedload(SchoolProgram.school),
            ),
            joinedload(AssessmentResult.student),
        )
        .filter(AssessmentResult.student_fk == student_id)
        .order_by(AssessmentResult.created_at.desc())
        .all()
    )

    return [
        AssessmentResultResponse(
            id=r.id,
            program_name=r.school_program.program.name,
            school_name=r.school_program.school.name,
            student_first_name=r.student.first_name,
            student_last_name=r.student.last_name,
            date=r.created_at,
            format=r.config.assessment_format,
            format_metadata=r.config.format_metadata,
            result=r.raw_result,
            version=r.config.version
        )
        for r in results
    ]
