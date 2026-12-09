from typing import TypedDict, Literal

from langgraph.graph import StateGraph, START, END

from app.mcp_client.agent_tools import query_opspilot


RequestType = Literal[
    "capabilities",
    "business",
    "workflows",
    "background_tasks",
]

TOOL_ROUTES = {
    "capabilities": "get_system_capabilities",
    "business": "get_business_summary",
    "workflows": "get_workflow_summary",
    "background_tasks": "get_background_task_summary",
}


class OperationalState(TypedDict, total=False):

    request_type: RequestType
    selected_tool: str
    result: dict
    status: str
    advisory_only: bool
    payment_authorized: bool


def route_request(state: OperationalState):

    request_type = state.get("request_type")

    selected_tool = TOOL_ROUTES.get(request_type)

    if selected_tool is None:

        return {
            "status": "rejected",
            "selected_tool": "",
            "result": {
                "message": "Unsupported operational request."
            },
            "advisory_only": True,
            "payment_authorized": False,
        }

    return {
        "selected_tool": selected_tool,
        "status": "routed",
        "advisory_only": True,
        "payment_authorized": False,
    }


def next_step(state: OperationalState):

    if state.get("status") == "rejected":
        return "finish"

    return "execute"


async def execute_tool(state: OperationalState):

    result = await query_opspilot.ainvoke({
        "tool_name": state["selected_tool"],
    })

    if (
        not isinstance(result, dict)
        or result.get("payment_authorized") is not False
        or result.get("advisory_only") is not True
    ):

        return {
            "status": "unavailable",
            "result": {
                "message": "Invalid operational response."
            },
            "advisory_only": True,
            "payment_authorized": False,
        }

    status = (
        "unavailable"
        if result.get("status") == "unavailable"
        else "completed"
    )

    return {
        "result": result,
        "status": status,
        "advisory_only": True,
        "payment_authorized": False,
    }


def finalize_response(state: OperationalState):

    return {
        "advisory_only": True,
        "payment_authorized": False,
    }


def build_operational_graph():

    builder = StateGraph(OperationalState)

    builder.add_node("route_request", route_request)
    builder.add_node("execute_tool", execute_tool)
    builder.add_node("finalize_response", finalize_response)

    builder.add_edge(START, "route_request")

    builder.add_conditional_edges(
        "route_request",
        next_step,
        {
            "execute": "execute_tool",
            "finish": "finalize_response",
        },
    )

    builder.add_edge(
        "execute_tool",
        "finalize_response",
    )

    builder.add_edge(
        "finalize_response",
        END,
    )

    return builder.compile()


operational_graph = build_operational_graph()


async def run_operational_workflow(request_type: str):

    return await operational_graph.ainvoke({
        "request_type": request_type,
    })
