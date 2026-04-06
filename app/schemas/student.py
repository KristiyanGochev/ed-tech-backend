import uuid
from datetime import datetime
from pydantic import BaseModel


class StudentResponse(BaseModel):
    id: uuid.UUID
    first_name: str
    last_name: str
    classroom_id: uuid.UUID
    is_active: bool
    enrolled_at: datetime
    left_at: datetime | None

    model_config = {"from_attributes": True}
