import httpx
from contextlib import asynccontextmanager
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client
from ..config import settings


@asynccontextmanager
async def connect(token: str, url: str | None = None, transport=None):
    async with httpx.AsyncClient(
        headers={"Authorization": "Bearer " + token}, timeout=30, transport=transport
    ) as http:
        async with streamable_http_client(
            url or settings().mcp_url, http_client=http
        ) as (read, write, _):
            async with ClientSession(read, write) as session:
                await session.initialize()
                yield session


async def call(session: ClientSession, name: str, arguments: dict):
    result = await session.call_tool(name, arguments)
    if result.structuredContent is not None:
        return result.structuredContent
    import json

    for content in result.content:
        if getattr(content, "type", None) == "text":
            try:
                return json.loads(content.text)
            except ValueError:
                pass
    return {
        "ok": False,
        "error": {"code": "MCP_ERROR", "message": "Tool request failed."},
    }
