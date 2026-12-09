import asyncio
import os
import sys

from unittest.mock import patch, MagicMock

import pytest

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from app.mcp_server.server import (
    get_system_capabilities,
    get_business_summary,
    get_workflow_summary,
    get_background_task_summary,
)

from app.mcp_server.business_tools import (
    get_database_summary,
    get_task_status_summary,
)


def test_system_capabilities():

    result = get_system_capabilities()

    assert result["application"] == "OpsPilot"
    assert result["access_mode"] == "read_only"
    assert result["payment_authorized"] is False


def test_business_summary():

    expected = {
        "vendors": 10,
        "purchase_orders": 20,
        "invoices": 15,
    }

    with patch(
        "app.mcp_server.server.get_database_summary",
        return_value=expected,
    ) as service:

        result = get_business_summary()

        assert result["status"] == "success"
        assert result["data"] == expected

        service.assert_called_once_with("business")


def test_workflow_summary():

    expected = {
        "approval_requests": 5,
        "background_tasks": 8,
    }

    with patch(
        "app.mcp_server.server.get_database_summary",
        return_value=expected,
    ) as service:

        result = get_workflow_summary()

        assert result["status"] == "success"
        assert result["data"] == expected

        service.assert_called_once_with("workflows")


def test_background_task_summary():

    with patch(
        "app.mcp_server.server.get_task_status_summary",
        return_value={"queued": 3},
    ):

        result = get_background_task_summary()

        assert result["status"] == "success"
        assert result["data"]["queued"] == 3


def test_invalid_summary_category():

    with pytest.raises(ValueError):

        get_database_summary("arbitrary_table")


@pytest.mark.parametrize(
    "function,args",
    [
        (get_database_summary, ("business",)),
        (get_task_status_summary, ()),
    ],
)
def test_admin_database_account_rejected(function, args):

    with patch(
        "app.mcp_server.business_tools.engine"
    ) as engine:

        connection = (
            engine.connect.return_value
            .__enter__.return_value
        )

        connection.execute.return_value.scalar_one.return_value = (
            "postgres"
        )

        with pytest.raises(PermissionError):

            function(*args)

        assert connection.execute.call_count == 2


def test_database_read_only_transaction():

    with patch(
        "app.mcp_server.business_tools.engine"
    ) as engine:

        connection = (
            engine.connect.return_value
            .__enter__.return_value
        )

        connection.execute.return_value.scalar_one.side_effect = [
            "opspilot_runtime",
            10,
            20,
            15,
        ]

        result = get_database_summary("business")

        assert result == {
            "vendors": 10,
            "purchase_orders": 20,
            "invoices": 15,
        }

        first_query = str(
            connection.execute.call_args_list[0].args[0]
        )

        assert first_query == "SET TRANSACTION READ ONLY"


def test_error_sanitization():

    with patch(
        "app.mcp_server.server.get_database_summary",
        side_effect=RuntimeError("Sensitive database details"),
    ):

        result = get_business_summary()

        assert result["status"] == "unavailable"
        assert "Sensitive database details" not in str(result)
        assert result["payment_authorized"] is False


def test_mcp_protocol():

    async def verify():

        parameters = StdioServerParameters(
            command=sys.executable,
            args=["-m", "app.mcp_server.server"],
            env={
                **os.environ,
                "DEBUG": "false",
            },
        )

        async with stdio_client(parameters) as streams:

            read, write = streams

            async with ClientSession(read, write) as session:

                await session.initialize()

                response = await session.list_tools()

                names = {
                    tool.name for tool in response.tools
                }

                assert names == {
                    "get_system_capabilities",
                    "get_business_summary",
                    "get_workflow_summary",
                    "get_background_task_summary",
                }

                for tool in response.tools:

                    assert tool.annotations.readOnlyHint is True
                    assert tool.annotations.destructiveHint is False

                result = await session.call_tool(
                    "get_system_capabilities",
                    arguments={},
                )

                assert not result.isError

                assert "OpsPilot" in str(result.content)

                assert "read_only" in str(result.content)

    asyncio.run(
        asyncio.wait_for(
            verify(),
            timeout=60,
        )
    )
