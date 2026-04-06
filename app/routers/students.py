import uuid
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.models.users import Student, Classroom
from app.schemas.student import StudentResponse

router = APIRouter(prefix="/api/v1", tags=["Students"])


@router.get("/schools/{school_id}/students", response_model=list[StudentResponse])
def get_students_by_school(school_id: uuid.UUID, db: Session = Depends(get_db)):
    students = (
        db.query(Student)
        .join(Classroom)
        .filter(
            Classroom.school_fk == school_id,
            Student.is_active == True
        )
        .all()
    )

    return [
        StudentResponse(
            id=s.id,
            first_name=s.first_name,
            last_name=s.last_name,
            classroom_id=s.classroom_fk,
            is_active=s.is_active,
            enrolled_at=s.enrolled_at,
            left_at=s.left_at
        )
        for s in students
    ]
