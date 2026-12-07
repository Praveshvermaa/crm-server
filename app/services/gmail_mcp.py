
from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastmcp import Client
from langchain.mcp import MCPAdapter


GMAIL_MCP_URL = "https://gmailmcp.googleapis.com/mcp/v1"


@asynccontextmanager
async def gmail_mcp_tools(
    access_token: str,
) -> AsyncIterator[list]:
    """
    Keep the user's authenticated Gmail MCP connection open
    for the entire agent execution.
    """

    if not access_token:
        raise ValueError("Google access token is required.")

    client = Client(
        GMAIL_MCP_URL,
        auth=access_token,
    )

    async with MCPAdapter(client) as adapter:
        tools = await adapter.list_tools()
        yield tools
