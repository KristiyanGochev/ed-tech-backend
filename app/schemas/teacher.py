import uuid
from pydantic import BaseModel


class TeacherResponse(BaseModel):
    id: uuid.UUID
    first_name: str
    last_name: str

    model_config = {"from_attributes": True}
