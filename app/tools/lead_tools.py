from typing import Literal

from langchain_core.tools import tool
from langchain_core.runnables import RunnableConfig
from sqlalchemy import select

from app.database import AsyncSessionLocal
from app.models.lead import Lead
from app.models.activity import Activity
from app.models.followup import FollowUp

from datetime import datetime, timedelta, timezone
from typing import Annotated, Literal

from pydantic import Field


@tool
async def search_leads(
    search: str | None = None,
    status: Literal["new", "contacted", "qualified", "lost"] | None = None,
    created_within_days: Annotated[
        int | None,
        Field(ge=1, le=365)
    ] = None,
    config: RunnableConfig = None,
):
    """
    Search the authenticated user's CRM leads.

    Can filter leads by name, email, company, status or date.
    """

    user_id = config["configurable"]["user_id"]

    async with AsyncSessionLocal() as db:

        query = select(Lead).where(
            Lead.user_id == user_id
        )

        if search:
            search_term = f"%{search}%"

            query = query.where(
                Lead.name.ilike(search_term)
                | Lead.email.ilike(search_term)
                | Lead.company.ilike(search_term)
            )

        if status:
            query = query.where(Lead.status == status)

        query = query.order_by(
            Lead.created_at.desc()
        ).limit(20)

        if created_within_days is not None:
            cutoff_date = datetime.now(timezone.utc) - timedelta(
            days=created_within_days ) 
            query = query.where(Lead.created_at >= cutoff_date)

        result = await db.execute(query)
        leads = result.scalars().all()

        return [
            {
                "id": lead.id,
                "name": lead.name,
                "email": lead.email,
                "company": lead.company,
                "status": lead.status,
                "phone": lead.phone,
            }
            for lead in leads
        ]



@tool
async def get_lead_details(
    lead_id: int,
    config: RunnableConfig = None,
):
    """
    Retrieve detailed information about a specific lead
    belonging to the authenticated user.
    """

    user_id = config["configurable"]["user_id"]

    async with AsyncSessionLocal() as db:
        query = select(Lead).where(
            Lead.id == lead_id,
            Lead.user_id == user_id,
        )

        result = await db.execute(query)
        lead = result.scalar_one_or_none()

        if lead is None:
            return "Lead not found."

        return {
            "id": lead.id,
            "name": lead.name,
            "email": lead.email,
            "phone": lead.phone,
            "company": lead.company,
            "status": lead.status,
            "created_at": lead.created_at.isoformat(),
        }



@tool
async def get_lead_activities(
    lead_id: int,
    config: RunnableConfig = None,
):
    """
    Retrieve the activity history of a specific lead
    belonging to the authenticated user.
    """

    user_id = config["configurable"]["user_id"]

    async with AsyncSessionLocal() as db:
        query = (
            select(Activity)
            .where(
                Activity.lead_id == lead_id,
                Activity.user_id == user_id,
            )
            .order_by(Activity.created_at.desc())
            .limit(50)
        )

        result = await db.execute(query)
        activities = result.scalars().all()

        return [
            {
                "id": activity.id,
                "type": activity.type,
                "description": activity.description,
                "created_at": activity.created_at.isoformat(),
            }
            for activity in activities
        ]


@tool
async def search_followups(
    status: Literal["pending", "completed", "cancelled"] | None = None,
    due_within_days: Annotated[
        int | None,
        Field(ge=1, le=365),
    ] = None,
    overdue_only: bool = False,
    config: RunnableConfig = None,
):
    """
    Search the authenticated user's follow-ups.
    Can filter by status, upcoming due date, or overdue status.
    """

    user_id = config["configurable"]["user_id"]

    async with AsyncSessionLocal() as db:
        now = datetime.now(timezone.utc)

        query = select(FollowUp).where(
            FollowUp.user_id == user_id
        )

        if status:
            query = query.where(FollowUp.status == status)

        if overdue_only:
            query = query.where(
                FollowUp.status == "pending",
                FollowUp.scheduled_at < now,
            )

        elif due_within_days is not None:
            end_date = now + timedelta(days=due_within_days)

            query = query.where(
                FollowUp.status == "pending",
                FollowUp.scheduled_at >= now,
                FollowUp.scheduled_at <= end_date,
            )

        query = query.order_by(
            FollowUp.scheduled_at.asc()
        ).limit(50)

        result = await db.execute(query)
        followups = result.scalars().all()

        return [
            {
                "id": item.id,
                "lead_id": item.lead_id,
                "title": item.title,
                "description": item.description,
                "scheduled_at": item.scheduled_at.isoformat(),
                "status": item.status,
            }
            for item in followups
        ]



@tool
async def search_followups(
    status: Literal["pending", "completed", "cancelled"] | None = None,
    due_within_days: Annotated[
        int | None,
        Field(ge=1, le=365),
    ] = None,
    overdue_only: bool = False,
    config: RunnableConfig = None,
):
    """
    Search the authenticated user's follow-ups.
    Can filter by status, upcoming due date, or overdue status.
    """

    user_id = config["configurable"]["user_id"]

    async with AsyncSessionLocal() as db:
        now = datetime.now(timezone.utc)

        query = select(FollowUp).where(
            FollowUp.user_id == user_id
        )

        if status:
            query = query.where(FollowUp.status == status)

        if overdue_only:
            query = query.where(
                FollowUp.status == "pending",
                FollowUp.scheduled_at < now,
            )

        elif due_within_days is not None:
            end_date = now + timedelta(days=due_within_days)

            query = query.where(
                FollowUp.status == "pending",
                FollowUp.scheduled_at >= now,
                FollowUp.scheduled_at <= end_date,
            )

        query = query.order_by(
            FollowUp.scheduled_at.asc()
        ).limit(50)

        result = await db.execute(query)
        followups = result.scalars().all()

        return [
            {
                "id": item.id,
                "lead_id": item.lead_id,
                "title": item.title,
                "description": item.description,
                "scheduled_at": item.scheduled_at.isoformat(),
                "status": item.status,
            }
            for item in followups
        ]



@tool
async def create_lead(
    name: str,
    email: str,
    phone: str | None = None,
    company: str | None = None,
    source: str | None = None,
    config: RunnableConfig = None,
):
    """
    Create a new lead for the authenticated CRM user.
    """

    user_id = config["configurable"]["user_id"]

    async with AsyncSessionLocal() as db:
        lead = Lead(
            name=name,
            email=email,
            phone=phone,
            company=company,
            source=source,
            status="new",
            user_id=user_id,
        )

        db.add(lead)

        await db.commit()
        await db.refresh(lead)

        return {
            "id": lead.id,
            "name": lead.name,
            "email": lead.email,
            "company": lead.company,
            "status": lead.status,
            "message": "Lead created successfully.",
        }
