import os
import logging

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations


# MCP stdio reserves stdout for protocol messages.
os.environ["DEBUG"] = "false"

# Read-only MCP tools do not require an LLM API key.
if __name__ == "__main__":
    os.environ.setdefault("GROQ_API_KEY", "unused-mcp-placeholder")


from app.mcp_server.business_tools import (
    get_database_summary,
    get_task_status_summary,
)


logger = logging.getLogger(__name__)

mcp = FastMCP("OpsPilot")

READ_ONLY = ToolAnnotations(
    readOnlyHint=True,
    destructiveHint=False,
    idempotentHint=True,
    openWorldHint=False,
)


def safe_summary(function, *args):

    try:

        return {
            "status": "success",
            "data": function(*args),
            "advisory_only": True,
            "payment_authorized": False,
        }

    except Exception as exc:

        logger.warning(
            "MCP operation failed: %s",
            type(exc).__name__,
        )

        return {
            "status": "unavailable",
            "message": "Operational summary unavailable.",
            "advisory_only": True,
            "payment_authorized": False,
        }


@mcp.tool(annotations=READ_ONLY)
def get_system_capabilities() -> dict:
    """Describe the available OpsPilot capabilities."""

    return {
        "application": "OpsPilot",
        "capabilities": [
            "vendor_management",
            "purchase_order_management",
            "invoice_validation",
            "document_intelligence",
            "policy_retrieval",
            "approval_workflows",
            "background_tasks",
        ],
        "access_mode": "read_only",
        "advisory_only": True,
        "payment_authorized": False,
    }


@mcp.tool(annotations=READ_ONLY)
def get_business_summary() -> dict:
    """Return aggregate vendor, purchase order and invoice counts."""

    return safe_summary(
        get_database_summary,
        "business",
    )


@mcp.tool(annotations=READ_ONLY)
def get_workflow_summary() -> dict:
    """Return aggregate approval and background task counts."""

    return safe_summary(
        get_database_summary,
        "workflows",
    )


@mcp.tool(annotations=READ_ONLY)
def get_background_task_summary() -> dict:
    """Return aggregate background task counts by execution status."""

    return safe_summary(
        get_task_status_summary
    )


if __name__ == "__main__":

    logging.basicConfig(level=logging.WARNING)

    mcp.run(transport="stdio")
