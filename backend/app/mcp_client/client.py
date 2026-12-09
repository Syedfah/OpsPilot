import asyncio
import json
import os
import sys
import logging

from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


logger = logging.getLogger(__name__)

ALLOWED_TOOLS = frozenset({
    "get_system_capabilities",
    "get_business_summary",
    "get_workflow_summary",
    "get_background_task_summary",
})

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def build_server_parameters():

    allowed_environment = (
        "SYSTEMROOT",
        "WINDIR",
        "PATH",
        "TEMP",
        "TMP",
        "USERPROFILE",
        "APPDATA",
        "LOCALAPPDATA",
        "DB_USERNAME",
        "DB_PASSWORD",
        "DB_HOST",
        "DB_PORT",
        "DB_NAME",
    )

    environment = {
        key: os.environ[key]
        for key in allowed_environment
        if key in os.environ
    }

    environment["DEBUG"] = "false"

    return StdioServerParameters(
        command=sys.executable,
        args=["-m", "app.mcp_server.server"],
        cwd=str(PROJECT_ROOT),
        env=environment,
    )


async def discover_tools():

    async def execute():

        async with stdio_client(
            build_server_parameters()
        ) as streams:

            async with ClientSession(*streams) as session:

                await session.initialize()

                response = await session.list_tools()

                return sorted(
                    tool.name
                    for tool in response.tools
                    if tool.name in ALLOWED_TOOLS
                )

    return await asyncio.wait_for(
        execute(),
        timeout=30,
    )


async def invoke_mcp_tool(
    tool_name: str,
    timeout: float = 30,
):

    if tool_name not in ALLOWED_TOOLS:
        raise ValueError("MCP tool is not permitted.")

    if not 0 < timeout <= 120:
        raise ValueError("Invalid MCP timeout.")

    async def execute():

        async with stdio_client(
            build_server_parameters()
        ) as streams:

            async with ClientSession(*streams) as session:

                await session.initialize()

                available = await session.list_tools()

                names = {
                    tool.name for tool in available.tools
                }

                if tool_name not in names:
                    raise RuntimeError("MCP tool unavailable.")

                result = await session.call_tool(
                    tool_name,
                    arguments={},
                )

                if result.isError:
                    raise RuntimeError("MCP execution failed.")

                structured = result.structuredContent

                if isinstance(structured, dict):

                    data = structured.get(
                        "result",
                        structured,
                    )

                else:

                    texts = [
                        item.text
                        for item in result.content
                        if item.type == "text"
                    ]

                    if len(texts) != 1:
                        raise ValueError("Unexpected MCP response.")

                    data = json.loads(texts[0])

                if not isinstance(data, dict):
                    raise ValueError("Invalid MCP response.")

                if data.get("payment_authorized") is not False:
                    raise ValueError("Unsafe MCP response.")

                if data.get("advisory_only") is not True:
                    raise ValueError("Unsafe MCP response.")

                return data

    try:

        return await asyncio.wait_for(
            execute(),
            timeout=timeout,
        )

    except Exception as exc:

        logger.warning(
            "MCP client operation failed: %s",
            type(exc).__name__,
        )

        return {
            "status": "unavailable",
            "message": "MCP operation unavailable.",
            "advisory_only": True,
            "payment_authorized": False,
        }
