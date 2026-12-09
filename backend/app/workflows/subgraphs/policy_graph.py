from langgraph.graph import StateGraph, START, END

from app.workflows.supervisor_state import SupervisorState
from app.workflows.monitoring import monitored_node

from app.agents.policy_agent import policy_agent


def build_policy_graph():

    builder = StateGraph(SupervisorState)

    builder.add_node(
        "analyze_policy",
        monitored_node(
            "policy_analysis",
            policy_agent,
        ),
    )

    builder.add_edge(
        START,
        "analyze_policy",
    )

    builder.add_edge(
        "analyze_policy",
        END,
    )

    return builder.compile()


policy_graph = build_policy_graph()
