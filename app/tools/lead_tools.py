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
from langgraph.types import interrupt

import logging
import time
from functools import wraps

from zoneinfo import ZoneInfo
from app.config.settings import settings

DEFAULT_TZ = ZoneInfo(settings.DEFAULT_TIMEZONE)

logger = logging.getLogger(__name__)

from app.schemas.lead import (
    LeadCreate,
    LeadBatchCreate,
    LeadBatchUpdateItem,
)

from app.schemas.followup import FollowUpBatchUpdateItem

def log_tool_execution(func):

    @wraps(func)
    async def wrapper(*args, **kwargs):

        tool_name = func.__name__
        start_time = time.perf_counter()

        # Do not log internal RunnableConfig.
        logged_args = {
            key: value
            for key, value in kwargs.items()
            if key != "config"
        }

        logger.info(
            "TOOL STARTED | name=%s | args=%s",
            tool_name,
            logged_args,
        )

        try:
            result = await func(*args, **kwargs)

            duration = time.perf_counter() - start_time

            # Avoid logging complete CRM records.
            if isinstance(result, dict):
                summary = {
                    key: result[key]
                    for key in ("id", "lead_id", "status", "message")
                    if key in result
                }
            elif isinstance(result, list):
                summary = f"{len(result)} records returned"
            else:
                summary = result

            logger.info(
                "TOOL COMPLETED | name=%s | duration=%.2fs | result=%s",
                tool_name,
                duration,
                summary,
            )

            return result

        except Exception as exc:
            duration = time.perf_counter() - start_time

            # LangGraph interrupts are expected during HITL.
            if exc.__class__.__name__ == "GraphInterrupt":
                logger.info(
                    "TOOL INTERRUPTED | name=%s | duration=%.2fs",
                    tool_name,
                    duration,
                )
            else:
                logger.exception(
                    "TOOL FAILED | name=%s | duration=%.2fs",
                    tool_name,
                    duration,
                )

            raise

    return wrapper





@tool
@log_tool_execution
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
@log_tool_execution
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
@log_tool_execution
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
@log_tool_execution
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
@log_tool_execution
async def create_leads(
    leads: list[LeadCreate],
    config: RunnableConfig = None,
):
    """Create multiple leads for the authenticated CRM user."""

    user_id = config["configurable"]["user_id"]

    if not leads:
        return {"success": False, "message": "At least one lead is required."}

    approval = interrupt({
        "action": "create_leads",
        "message": f"The agent wants to create {len(leads)} leads.",
        "leads": [lead.model_dump(mode="json") for lead in leads],
    })

    if not approval:
        return {"success": False, "message": "Lead creation rejected."}

    async with AsyncSessionLocal() as db:
        try:
            new_leads = [
                Lead(
                    name=item.name,
                    email=str(item.email),
                    phone=item.phone,
                    company=item.company,
                    source=item.source,
                    status="new",
                    user_id=user_id,
                )
                for item in leads
            ]

            db.add_all(new_leads)
            await db.commit()

            for lead in new_leads:
                await db.refresh(lead)

            return {
                "success": True,
                "total_created": len(new_leads),
                "results": [
                    {
                        "id": lead.id,
                        "name": lead.name,
                        "email": lead.email,
                        "company": lead.company,
                        "status": lead.status,
                    }
                    for lead in new_leads
                ],
                "message": f"Successfully created {len(new_leads)} leads.",
            }

        except Exception:
            await db.rollback()
            raise


@tool
@log_tool_execution
async def update_leads(
    updates: list[LeadBatchUpdateItem],
    config: RunnableConfig = None,
):
    """Update multiple leads belonging to the authenticated user."""

    user_id = config["configurable"]["user_id"]

    if not updates:
        return {"success": False, "message": "At least one update is required."}

    lead_ids = [item.lead_id for item in updates]

    if len(lead_ids) != len(set(lead_ids)):
        return {"success": False, "message": "Duplicate lead IDs are not allowed."}

    prepared_updates = []

    for item in updates:
        changes = item.model_dump(
            exclude={"lead_id"},
            exclude_unset=True,
        )
        changes = {
            key: value
            for key, value in changes.items()
            if value is not None
        }

        if not changes:
            return {
                "success": False,
                "message": f"No update fields provided for lead {item.lead_id}.",
            }

        prepared_updates.append({
            "lead_id": item.lead_id,
            "changes": changes,
        })

    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(Lead.id).where(
                Lead.id.in_(lead_ids),
                Lead.user_id == user_id,
            )
        )

        found_ids = set(result.scalars().all())
        missing_ids = [i for i in lead_ids if i not in found_ids]

        if missing_ids:
            return {
                "success": False,
                "message": "Some leads were not found or do not belong to you.",
                "invalid_lead_ids": missing_ids,
            }

    approval = interrupt({
        "action": "update_leads",
        "message": f"The agent wants to update {len(lead_ids)} leads.",
        "updates": prepared_updates,
    })

    if not approval:
        return {"success": False, "message": "Lead updates rejected."}

    async with AsyncSessionLocal() as db:
        try:
            result = await db.execute(
                select(Lead).where(
                    Lead.id.in_(lead_ids),
                    Lead.user_id == user_id,
                )
            )
            leads_by_id = {lead.id: lead for lead in result.scalars().all()}

            if len(leads_by_id) != len(lead_ids):
                return {
                    "success": False,
                    "message": "Some leads are no longer available. No updates were applied.",
                }

            for item in prepared_updates:
                lead = leads_by_id[item["lead_id"]]

                for key, value in item["changes"].items():
                    setattr(lead, key, value)

            await db.commit()

            for lead in leads_by_id.values():
                await db.refresh(lead)

            return {
                "success": True,
                "total_updated": len(lead_ids),
                "results": [
                    {
                        "id": lead.id,
                        "name": lead.name,
                        "email": lead.email,
                        "company": lead.company,
                        "status": lead.status,
                    }
                    for lead in leads_by_id.values()
                ],
                "message": f"Successfully updated {len(lead_ids)} leads.",
            }

        except Exception:
            await db.rollback()
            raise

@tool
@log_tool_execution
async def log_lead_activities(
    lead_ids: list[int],
    activity_type: Literal["call", "email", "meeting", "note"],
    description: str,
    config: RunnableConfig = None,
):
    """Record the same activity for multiple leads."""

    user_id = config["configurable"]["user_id"]

    if not lead_ids:
        return {"success": False, "message": "At least one lead ID is required."}

    if len(lead_ids) != len(set(lead_ids)):
        return {"success": False, "message": "Duplicate lead IDs are not allowed."}

    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(Lead.id).where(
                Lead.id.in_(lead_ids),
                Lead.user_id == user_id,
            )
        )

        found_ids = set(result.scalars().all())
        missing_ids = [i for i in lead_ids if i not in found_ids]

        if missing_ids:
            return {
                "success": False,
                "message": "Some leads were not found or do not belong to you.",
                "invalid_lead_ids": missing_ids,
            }

    approval = interrupt({
        "action": "log_lead_activities",
        "message": f"The agent wants to record an activity for {len(lead_ids)} leads.",
        "lead_ids": lead_ids,
        "activity_type": activity_type,
        "description": description,
    })

    if not approval:
        return {"success": False, "message": "Activity logging rejected."}

    async with AsyncSessionLocal() as db:
        try:
            result = await db.execute(
                select(Lead.id).where(
                    Lead.id.in_(lead_ids),
                    Lead.user_id == user_id,
                )
            )

            found_ids = set(result.scalars().all())

            if len(found_ids) != len(lead_ids):
                return {
                    "success": False,
                    "message": "Some leads are no longer available. No activities were recorded.",
                }

            activities = [
                Activity(
                    lead_id=lead_id,
                    user_id=user_id,
                    type=activity_type,
                    description=description,
                )
                for lead_id in lead_ids
            ]

            db.add_all(activities)
            await db.commit()

            for activity in activities:
                await db.refresh(activity)

            return {
                "success": True,
                "total_created": len(activities),
                "results": [
                    {
                        "id": activity.id,
                        "lead_id": activity.lead_id,
                        "type": activity.type,
                        "description": activity.description,
                    }
                    for activity in activities
                ],
                "message": f"Successfully recorded {len(activities)} activities.",
            }

        except Exception:
            await db.rollback()
            raise


@tool
@log_tool_execution
async def create_followups(
    lead_ids: list[int],
    title: str,
    scheduled_at: datetime,
    description: str | None = None,
    config: RunnableConfig = None,
):
    """
    Schedule the same follow-up for multiple leads belonging
    to the authenticated user.
    """

    user_id = config["configurable"]["user_id"]

    # Validate input
    if not lead_ids:
        return {
            "success": False,
            "message": "At least one lead ID is required.",
        }

    # Reject duplicate IDs rather than silently processing them.
    if len(lead_ids) != len(set(lead_ids)):
        return {
            "success": False,
            "message": "Duplicate lead IDs are not allowed.",
        }
    
    from zoneinfo import ZoneInfo

    if scheduled_at.tzinfo is None:
        scheduled_at = scheduled_at.replace(tzinfo=DEFAULT_TZ)
    else:
        scheduled_at = scheduled_at.astimezone(DEFAULT_TZ)

    async with AsyncSessionLocal() as db:

        # Validate that every lead belongs to the current user.
        result = await db.execute(
            select(Lead.id).where(
                Lead.id.in_(lead_ids),
                Lead.user_id == user_id,
            )
        )

        found_ids = set(result.scalars().all())
        missing_ids = [
            lead_id for lead_id in lead_ids
            if lead_id not in found_ids
        ]

        if missing_ids:
            return {
                "success": False,
                "message": "Some leads were not found or do not belong to you.",
                "invalid_lead_ids": missing_ids,
            }

    # One approval for the entire batch.
    approval = interrupt({
        "action": "create_followups",
        "message": f"The agent wants to schedule follow-ups for {len(lead_ids)} leads.",
        "lead_ids": lead_ids,
        "title": title,
        "description": description,
        "scheduled_at": scheduled_at.isoformat(),
    })

    if not approval:
        return {
            "success": False,
            "message": "Follow-up creation rejected.",
        }

    # Execute the approved batch.
    async with AsyncSessionLocal() as db:
        try:
            # Revalidate ownership after approval.
            result = await db.execute(
                select(Lead.id).where(
                    Lead.id.in_(lead_ids),
                    Lead.user_id == user_id,
                )
            )

            found_ids = set(result.scalars().all())
            missing_ids = [
                lead_id for lead_id in lead_ids
                if lead_id not in found_ids
            ]

            if missing_ids:
                return {
                    "success": False,
                    "message": "Some leads are no longer available. No follow-ups were created.",
                    "invalid_lead_ids": missing_ids,
                }

            followups = [
                FollowUp(
                    lead_id=lead_id,
                    user_id=user_id,
                    title=title,
                    description=description,
                    scheduled_at=scheduled_at,
                    status="pending",
                )
                for lead_id in lead_ids
            ]

            db.add_all(followups)

            await db.commit()

            for followup in followups:
                await db.refresh(followup)

            return {
                "success": True,
                "total_created": len(followups),
                "results": [
                    {
                        "id": followup.id,
                        "lead_id": followup.lead_id,
                        "title": followup.title,
                        "scheduled_at": followup.scheduled_at.isoformat(),
                        "status": followup.status,
                    }
                    for followup in followups
                ],
                "message": f"Successfully scheduled {len(followups)} follow-ups.",
            }

        except Exception:
            await db.rollback()
            raise


@tool
@log_tool_execution
async def update_followups(
    updates: list[FollowUpBatchUpdateItem],
    config: RunnableConfig = None,
):
    """Update multiple follow-ups belonging to the authenticated user."""

    user_id = config["configurable"]["user_id"]

    if not updates:
        return {"success": False, "message": "At least one update is required."}

    followup_ids = [item.followup_id for item in updates]

    if len(followup_ids) != len(set(followup_ids)):
        return {
            "success": False,
            "message": "Duplicate follow-up IDs are not allowed.",
        }

    prepared_updates = []

    for item in updates:
        changes = item.model_dump(
            exclude={"followup_id"},
            exclude_unset=True,
        )

        changes = {
            key: value
            for key, value in changes.items()
            if value is not None
        }

        if not changes:
            return {
                "success": False,
                "message": f"No update fields provided for follow-up {item.followup_id}.",
            }

        if "scheduled_at" in changes:
            scheduled_at = changes["scheduled_at"]

            if scheduled_at.tzinfo is None:
                changes["scheduled_at"] = scheduled_at.replace(tzinfo=DEFAULT_TZ)
            else:
                changes["scheduled_at"] = scheduled_at.astimezone(DEFAULT_TZ)

        prepared_updates.append({
            "followup_id": item.followup_id,
            "changes": changes,
        })

    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(FollowUp.id).where(
                FollowUp.id.in_(followup_ids),
                FollowUp.user_id == user_id,
            )
        )

        found_ids = set(result.scalars().all())
        missing_ids = [i for i in followup_ids if i not in found_ids]

        if missing_ids:
            return {
                "success": False,
                "message": "Some follow-ups were not found or do not belong to you.",
                "invalid_followup_ids": missing_ids,
            }

    approval = interrupt({
        "action": "update_followups",
        "message": f"The agent wants to update {len(followup_ids)} follow-ups.",
        "updates": [
            {
                "followup_id": item["followup_id"],
                "changes": {
                    key: value.isoformat() if isinstance(value, datetime) else value
                    for key, value in item["changes"].items()
                },
            }
            for item in prepared_updates
        ],
    })

    if not approval:
        return {"success": False, "message": "Follow-up updates rejected."}

    async with AsyncSessionLocal() as db:
        try:
            result = await db.execute(
                select(FollowUp).where(
                    FollowUp.id.in_(followup_ids),
                    FollowUp.user_id == user_id,
                )
            )

            followups_by_id = {
                followup.id: followup
                for followup in result.scalars().all()
            }

            if len(followups_by_id) != len(followup_ids):
                return {
                    "success": False,
                    "message": "Some follow-ups are no longer available. No updates were applied.",
                }

            for item in prepared_updates:
                followup = followups_by_id[item["followup_id"]]

                for key, value in item["changes"].items():
                    setattr(followup, key, value)

            await db.commit()

            for followup in followups_by_id.values():
                await db.refresh(followup)

            return {
                "success": True,
                "total_updated": len(followup_ids),
                "results": [
                    {
                        "id": followup.id,
                        "lead_id": followup.lead_id,
                        "title": followup.title,
                        "scheduled_at": followup.scheduled_at.isoformat(),
                        "status": followup.status,
                    }
                    for followup in followups_by_id.values()
                ],
                "message": f"Successfully updated {len(followup_ids)} follow-ups.",
            }

        except Exception:
            await db.rollback()
            raise