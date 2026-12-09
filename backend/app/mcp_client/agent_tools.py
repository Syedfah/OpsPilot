from typing import Literal

from langchain_core.tools import tool

from app.mcp_client.client import invoke_mcp_tool


ToolName = Literal[
    "get_system_capabilities",
    "get_business_summary",
    "get_workflow_summary",
    "get_background_task_summary",
]


@tool
async def query_opspilot(tool_name: ToolName) -> dict:
    """Retrieve an approved read-only OpsPilot operational summary."""

    return await invoke_mcp_tool(tool_name)
