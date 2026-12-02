
import asyncio
import selectors

from app.tools.lead_tools import (
    search_leads,
    get_lead_details,
    get_lead_activities,
    search_followups,
)


CONFIG = {
    "configurable": {
        "user_id": 1,
    }
}


async def main():

    print("\n========== 1. SEARCH LEADS ==========")

    leads = await search_leads.ainvoke(
        {
            "search": None,
            "status": None,
            "created_within_days": None,
        },
        config=CONFIG,
    )

    print(leads)

    print("\n========== 2. GET LEAD DETAILS ==========")

    # Use an actual lead ID returned by search_leads.
    if leads:
        lead_id = leads[0]["id"]

        details = await get_lead_details.ainvoke(
            {"lead_id": lead_id},
            config=CONFIG,
        )
        print(details)

        print("\n========== 3. GET LEAD ACTIVITIES ==========")

        activities = await get_lead_activities.ainvoke(
            {"lead_id": lead_id},
            config=CONFIG,
        )
        print(activities)

    else:
        print("No leads found. Skipping details and activities tests.")

    print("\n========== 4. SEARCH FOLLOWUPS ==========")

    followups = await search_followups.ainvoke(
        {
            "status": None,
            "due_within_days": None,
            "overdue_only": False,
        },
        config=CONFIG,
    )

    print(followups)


if __name__ == "__main__":
    asyncio.run(
        main(),
        loop_factory=lambda: asyncio.SelectorEventLoop(
            selectors.SelectSelector()
        ),
    )
