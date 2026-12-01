import asyncio
import selectors

from app.tools.lead_tools import search_leads


async def main():
   result = await search_leads.ainvoke(
    {
        "search": None,
        "status": None,
        "created_within_days": 7,
    },
    config={
        "configurable": {
            "user_id": 1,
        }
    },
)

   print(result)


if __name__ == "__main__":
    asyncio.run(
        main(),
        loop_factory=lambda: asyncio.SelectorEventLoop(
            selectors.SelectSelector()
        ),
    )