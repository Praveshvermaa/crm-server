from datetime import datetime
from typing import Literal
from pydantic import BaseModel, ConfigDict, EmailStr, model_validator


LeadStatus = Literal["new", "contacted", "qualified", "lost"]

class LeadCreate(BaseModel):
    name: str
    email: EmailStr
    phone: str | None = None
    company: str | None = None
    source: str | None = None


class LeadUpdate(BaseModel):
    name: str | None = None
    email: EmailStr | None = None
    phone: str | None = None
    company: str | None = None
    source: str | None = None
    status: LeadStatus = None

    @model_validator(mode="after")
    def validate_required_fields(self):
        for field in ("name", "email"):
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null")

        return self


class LeadResponse(BaseModel):
    id: int
    name: str
    email: EmailStr
    phone: str | None
    company: str | None
    source: str | None
    status: str
    user_id: int
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)

class LeadBatchCreate(BaseModel):
    leads: list[LeadCreate]


class LeadBatchUpdateItem(LeadUpdate):
    lead_id: int


class LeadBatchUpdate(BaseModel):
    updates: list[LeadBatchUpdateItem]