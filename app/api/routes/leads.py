from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, status, Query, Response
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, select, or_
from app.database import get_db
from app.models.lead import Lead
from app.models.user import User
from app.schemas.lead import LeadCreate, LeadResponse, LeadUpdate
from app.api.dependencies import get_current_user

from app.models.activity import Activity
from app.schemas.activity import ActivityCreate, ActivityResponse

from app.models.followup import FollowUp
from app.schemas.followup import (
    FollowUpCreate,
    FollowUpUpdate,
    FollowUpResponse,
)


lead_router = APIRouter(
    prefix = "/leads",
    tags = ["leads"],
)

# leads routes
@lead_router.post(
    "/",
    response_model=LeadResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_lead(
    lead_data: LeadCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    new_lead = Lead(
        **lead_data.model_dump(),
        user_id=current_user.id,
    )

    db.add(new_lead)

    try:
        await db.commit()
        await db.refresh(new_lead)
    except Exception:
        await db.rollback()
        raise

    return new_lead

@lead_router.get("/", response_model=list[LeadResponse])
async def get_leads(
    search: str | None = None,
    status_filter: Literal["new", "contacted", "qualified", "lost"] | None = None,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = select(Lead).where(
        Lead.user_id == current_user.id
    )

    if search:
        search_term = f"%{search}%"

        query = query.where(
            or_(
                Lead.name.ilike(search_term),
                Lead.email.ilike(search_term),
                Lead.company.ilike(search_term),
            )
        )

    if status_filter:
        query = query.where(
            Lead.status == status_filter
        )

    query = (
        query
        .order_by(Lead.created_at.desc())
        .offset(skip)
        .limit(limit)
    )

    result = await db.execute(query)

    return result.scalars().all()


@lead_router.get("/{lead_id}", response_model=LeadResponse)
async def get_lead(
    lead_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(Lead).where(
            Lead.id == lead_id,
            Lead.user_id == current_user.id,
        )
    )

    lead = result.scalar_one_or_none()

    if not lead:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Lead not found",
        )

    return lead


@lead_router.patch("/{lead_id}", response_model=LeadResponse)
async def update_lead(
    lead_id: int,
    lead_data: LeadUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(Lead).where(
            Lead.id == lead_id,
            Lead.user_id == current_user.id,
        )
    )

    lead = result.scalar_one_or_none()

    if not lead:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Lead not found",
        )

    update_data = lead_data.model_dump(exclude_unset=True)

    for field, value in update_data.items():
        setattr(lead, field, value)

    try:
        await db.commit()
        await db.refresh(lead)
    except Exception:
        await db.rollback()
        raise

    return lead


@lead_router.delete(
    "/{lead_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_lead(
    lead_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(Lead).where(
            Lead.id == lead_id,
            Lead.user_id == current_user.id,
        )
    )

    lead = result.scalar_one_or_none()

    if not lead:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Lead not found",
        )

    await db.delete(lead)
    await db.commit()

    return Response(status_code=status.HTTP_204_NO_CONTENT)




# activities routes 

@lead_router.post(
    "/{lead_id}/activities",
    response_model=ActivityResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_activity(
    lead_id: int,
    activity_data: ActivityCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(Lead).where(
            Lead.id == lead_id,
            Lead.user_id == current_user.id,
        )
    )

    lead = result.scalar_one_or_none()

    if not lead:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Lead not found",
        )

    new_activity = Activity(
        **activity_data.model_dump(),
        lead_id=lead.id,
        user_id=current_user.id,
    )

    db.add(new_activity)

    try:
        await db.commit()
        await db.refresh(new_activity)
    except Exception:
        await db.rollback()
        raise

    return new_activity


@lead_router.get(
    "/{lead_id}/activities",
    response_model=list[ActivityResponse],
)
async def get_activities(
    lead_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(Lead).where(
            Lead.id == lead_id,
            Lead.user_id == current_user.id,
        )
    )

    lead = result.scalar_one_or_none()

    if not lead:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Lead not found",
        )

    result = await db.execute(
        select(Activity)
        .where(
            Activity.lead_id == lead_id,
            Activity.user_id == current_user.id,
        )
        .order_by(Activity.created_at.desc())
    )

    return result.scalars().all()


#  follow up 
@lead_router.post(
    "/{lead_id}/followups",
    response_model=FollowUpResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_followup(
    lead_id: int,
    followup_data: FollowUpCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(Lead).where(
            Lead.id == lead_id,
            Lead.user_id == current_user.id,
        )
    )

    lead = result.scalar_one_or_none()

    if not lead:
        raise HTTPException(
            status_code=404,
            detail="Lead not found",
        )

    new_followup = FollowUp(
        **followup_data.model_dump(),
        lead_id=lead.id,
        user_id=current_user.id,
    )

    db.add(new_followup)

    try:
        await db.commit()
        await db.refresh(new_followup)
    except Exception:
        await db.rollback()
        raise

    return new_followup


@lead_router.get(
    "/{lead_id}/followups",
    response_model=list[FollowUpResponse],
)
async def get_followups(
    lead_id: int,
    status_filter: Literal["pending", "completed", "cancelled"] | None = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(Lead).where(
            Lead.id == lead_id,
            Lead.user_id == current_user.id,
        )
    )

    lead = result.scalar_one_or_none()

    if not lead:
        raise HTTPException(
            status_code=404,
            detail="Lead not found",
        )

    query = select(FollowUp).where(
        FollowUp.lead_id == lead_id,
        FollowUp.user_id == current_user.id,
    )

    if status_filter:
        query = query.where(FollowUp.status == status_filter)

    query = query.order_by(FollowUp.scheduled_at.asc())

    result = await db.execute(query)

    return result.scalars().all()

@lead_router.patch(
    "/{lead_id}/followups/{followup_id}",
    response_model=FollowUpResponse,
)
async def update_followup(
    lead_id: int,
    followup_id: int,
    followup_data: FollowUpUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(FollowUp).where(
            FollowUp.id == followup_id,
            FollowUp.lead_id == lead_id,
            FollowUp.user_id == current_user.id,
        )
    )

    followup = result.scalar_one_or_none()

    if not followup:
        raise HTTPException(
            status_code=404,
            detail="Follow-up not found",
        )

    update_data = followup_data.model_dump(exclude_unset=True)

    for field, value in update_data.items():
        setattr(followup, field, value)

    try:
        await db.commit()
        await db.refresh(followup)
    except Exception:
        await db.rollback()
        raise

    return followup

@lead_router.delete(
    "/{lead_id}/followups/{followup_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_followup(
    lead_id: int,
    followup_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(FollowUp).where(
            FollowUp.id == followup_id,
            FollowUp.lead_id == lead_id,
            FollowUp.user_id == current_user.id,
        )
    )

    followup = result.scalar_one_or_none()

    if not followup:
        raise HTTPException(
            status_code=404,
            detail="Follow-up not found",
        )

    await db.delete(followup)
    await db.commit()

    return Response(status_code=status.HTTP_204_NO_CONTENT)
