import uuid
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.models.assessment import SchoolProgram, SchoolProgramConfig
from app.schemas.config import ConfigCreate, ConfigResponse

router = APIRouter(prefix="/api/v1", tags=["Configurations"])


@router.post("/configurations", response_model=ConfigResponse, status_code=201)
def create_configuration(payload: ConfigCreate, db: Session = Depends(get_db)):
    try:
        # 1. Verify the school is enrolled in this program
        school_program = db.query(SchoolProgram).filter(
            SchoolProgram.school_fk == payload.school_id,
            SchoolProgram.program_fk == payload.program_id,
            SchoolProgram.is_active == True
        ).first()

        if not school_program:
            raise HTTPException(
                status_code=404,
                detail="School is not enrolled in this program."
            )

        # 2. Deactivate the current active config if one exists
        existing_config = db.query(SchoolProgramConfig).filter(
            SchoolProgramConfig.school_program_fk == school_program.id,
            SchoolProgramConfig.is_active == True
        ).first()

        next_version = 1
        if existing_config:
            existing_config.is_active = False
            existing_config.deactivated_at = datetime.now(timezone.utc)
            next_version = existing_config.version + 1

        # 3. Create the new active config
        new_config = SchoolProgramConfig(
            school_program_fk=school_program.id,
            assessment_format=payload.assessment_format,
            format_metadata=payload.format_metadata,
            version=next_version,
            is_active=True,
            activated_at=datetime.now(timezone.utc)
        )
        db.add(new_config)
        db.commit()
        db.refresh(new_config)

        return ConfigResponse(
            id=new_config.id,
            school_program_id=school_program.id,
            assessment_format=new_config.assessment_format,
            format_metadata=new_config.format_metadata,
            version=new_config.version,
            is_active=new_config.is_active,
            activated_at=new_config.activated_at,
            deactivated_at=new_config.deactivated_at
        )

    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=str(e))
