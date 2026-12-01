from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict


ActivityType = Literal["call", "email", "meeting", "note"]


class ActivityCreate(BaseModel):
    type: ActivityType
    description: str


class ActivityResponse(BaseModel):
    id: int
    type: ActivityType
    description: str
    lead_id: int
    user_id: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)