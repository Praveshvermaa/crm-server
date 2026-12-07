from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field
from pydantic import model_validator


FollowUpStatus = Literal["pending", "completed", "cancelled"]


class FollowUpCreate(BaseModel):
    title: str = Field(min_length=1, max_length=150)
    description: str | None = None
    scheduled_at: datetime


class FollowUpUpdate(BaseModel):
    title: str | None = Field(default=None, max_length=150)
    description: str | None = None
    scheduled_at: datetime | None = None
    status: FollowUpStatus | None = None

    @model_validator(mode="after")
    def validate_required_fields(self):
        for field in ("title", "scheduled_at"):
            if (
                field in self.model_fields_set
                and getattr(self, field) is None
            ):
                raise ValueError(f"{field} cannot be null")

        return self

class FollowUpResponse(BaseModel):
    id: int
    title: str
    description: str | None
    scheduled_at: datetime
    status: FollowUpStatus
    lead_id: int
    user_id: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class FollowUpBatchUpdate(FollowUpUpdate):
    followup_id: int

class FollowUpBatchUpdateItem(FollowUpUpdate):
    followup_id: int