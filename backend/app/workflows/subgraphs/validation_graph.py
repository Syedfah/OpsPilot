from langgraph.graph import StateGraph, START, END

from app.workflows.supervisor_state import SupervisorState
from app.workflows.monitoring import monitored_node

from app.agents.validation_agent import validation_agent


def build_validation_graph():

    builder = StateGraph(SupervisorState)

    builder.add_node(
        "validate_invoice",
        monitored_node(
            "invoice_validation",
            validation_agent,
        ),
    )

    builder.add_edge(
        START,
        "validate_invoice",
    )

    builder.add_edge(
        "validate_invoice",
        END,
    )

    return builder.compile()


validation_graph = build_validation_graph()
