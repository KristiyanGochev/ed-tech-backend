import uuid
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.models.assessment import SchoolProgram, SchoolProgramConfig
from app.models.organization import School, Program
from app.models.users import Teacher, SchoolTeacherMapping
from app.schemas.config import ConfigResponse
from app.schemas.organization import SchoolResponse, ProgramResponse
from app.schemas.teacher import TeacherResponse

router = APIRouter(prefix="/api/v1", tags=["Schools"])


@router.get("/schools", response_model=list[SchoolResponse])
def get_schools(db: Session = Depends(get_db)):
    return db.query(School).filter(School.is_active == True).all()


@router.get("/programs", response_model=list[ProgramResponse])
def get_programs(db: Session = Depends(get_db)):
    return db.query(Program).all()


@router.get("/schools/{school_id}/teachers", response_model=list[TeacherResponse])
def get_teachers_by_school(school_id: uuid.UUID, db: Session = Depends(get_db)):
    teachers = (
        db.query(Teacher)
        .join(SchoolTeacherMapping, SchoolTeacherMapping.teacher_fk == Teacher.id)
        .filter(
            SchoolTeacherMapping.school_fk == school_id,
            SchoolTeacherMapping.is_active == True
        )
        .all()
    )
    return teachers


@router.get(
    "/schools/{school_id}/programs/{program_id}/active-config",
    response_model=ConfigResponse
)
def get_active_config(school_id: uuid.UUID, program_id: uuid.UUID, db: Session = Depends(get_db)):
    school_program = db.query(SchoolProgram).filter(
        SchoolProgram.school_fk == school_id,
        SchoolProgram.program_fk == program_id,
        SchoolProgram.is_active == True
    ).first()

    if not school_program:
        raise HTTPException(status_code=404, detail="School is not enrolled in this program.")

    active_config = db.query(SchoolProgramConfig).filter(
        SchoolProgramConfig.school_program_fk == school_program.id,
        SchoolProgramConfig.is_active == True
    ).first()

    if not active_config:
        raise HTTPException(
            status_code=404,
            detail="No active assessment format configured for this school and program."
        )

    return ConfigResponse(
        id=active_config.id,
        school_program_id=school_program.id,
        assessment_format=active_config.assessment_format,
        format_metadata=active_config.format_metadata,
        version=active_config.version,
        is_active=active_config.is_active,
        activated_at=active_config.activated_at,
        deactivated_at=active_config.deactivated_at
    )
