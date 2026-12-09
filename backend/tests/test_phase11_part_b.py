import asyncio

from unittest.mock import patch, AsyncMock, MagicMock

import pytest

from app.mcp_client.client import (
    discover_tools,
    invoke_mcp_tool,
    ALLOWED_TOOLS,
)

from app.mcp_client.agent_tools import query_opspilot

from app.mcp_client.operational_graph import (
    run_operational_workflow,
)


def test_mcp_client_discovery():

    result = asyncio.run(discover_tools())

    assert set(result) == ALLOWED_TOOLS


def test_mcp_client_invocation():

    result = asyncio.run(
        invoke_mcp_tool("get_system_capabilities")
    )

    assert result["application"] == "OpsPilot"
    assert result["access_mode"] == "read_only"
    assert result["payment_authorized"] is False


def test_unapproved_tool_rejected():

    with pytest.raises(ValueError):

        asyncio.run(
            invoke_mcp_tool("execute_arbitrary_sql")
        )


def test_invalid_timeout():

    with pytest.raises(ValueError):

        asyncio.run(
            invoke_mcp_tool(
                "get_system_capabilities",
                timeout=0,
            )
        )


def test_mcp_failure_handling():

    with patch(
        "app.mcp_client.client.stdio_client",
        side_effect=RuntimeError("Sensitive internal error"),
    ):

        result = asyncio.run(
            invoke_mcp_tool("get_business_summary")
        )

        assert result["status"] == "unavailable"
        assert "Sensitive internal error" not in str(result)


def test_langchain_tool_integration():

    result = asyncio.run(
        query_opspilot.ainvoke({
            "tool_name": "get_system_capabilities",
        })
    )

    assert result["application"] == "OpsPilot"


@pytest.mark.parametrize(
    "request_type,expected_tool",
    [
        ("capabilities", "get_system_capabilities"),
        ("business", "get_business_summary"),
        ("workflows", "get_workflow_summary"),
        ("background_tasks", "get_background_task_summary"),
    ],
)
def test_graph_tool_routing(
    request_type,
    expected_tool,
):

    expected = {
        "status": "success",
        "data": {},
        "advisory_only": True,
        "payment_authorized": False,
    }

    with patch(
        "app.mcp_client.operational_graph.query_opspilot",
        new_callable=MagicMock,
    ) as mocked_tool:
        tool = mocked_tool.ainvoke = AsyncMock(return_value=expected)


        result = asyncio.run(
            run_operational_workflow(request_type)
        )

        assert result["status"] == "completed"
        assert result["selected_tool"] == expected_tool

        tool.assert_awaited_once_with({
            "tool_name": expected_tool,
        })


def test_graph_invalid_request():

    with patch(
        "app.mcp_client.operational_graph.query_opspilot",
        new_callable=MagicMock,
    ) as mocked_tool:
        tool = mocked_tool.ainvoke = AsyncMock()


        result = asyncio.run(
            run_operational_workflow("authorize_payment")
        )

        assert result["status"] == "rejected"
        assert result["payment_authorized"] is False

        tool.assert_not_awaited()


def test_graph_unavailable_tool():

    with patch(
        "app.mcp_client.operational_graph.query_opspilot",
        new_callable=MagicMock,
    ) as mocked_tool:

        mocked_tool.ainvoke = AsyncMock(
            return_value={
                "status": "unavailable",
                "advisory_only": True,
                "payment_authorized": False,
            }
        )

        result = asyncio.run(
            run_operational_workflow("business")
        )

        assert result["status"] == "unavailable"


def test_graph_unsafe_response():

    with patch(
        "app.mcp_client.operational_graph.query_opspilot",
        new_callable=MagicMock,
    ) as mocked_tool:

        mocked_tool.ainvoke = AsyncMock(
            return_value={
                "payment_authorized": True,
                "advisory_only": False,
            }
        )

        result = asyncio.run(
            run_operational_workflow("business")
        )

        assert result["status"] == "unavailable"
        assert result["payment_authorized"] is False


def test_end_to_end_mcp_graph():

    result = asyncio.run(
        run_operational_workflow("capabilities")
    )

    assert result["status"] == "completed"
    assert result["result"]["application"] == "OpsPilot"
    assert result["payment_authorized"] is False
