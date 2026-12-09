from langgraph.graph import StateGraph, START, END

from app.workflows.supervisor_state import SupervisorState
from app.workflows.monitoring import monitored_node

from app.agents.document_agent import document_agent
from app.agents.extraction_agent import extraction_agent


def route_document(state):

    if state.get("status") == "processing":
        return "extract"

    return "stop"


def build_document_graph():

    builder = StateGraph(SupervisorState)

    builder.add_node(
        "process_document",
        monitored_node(
            "document_processing",
            document_agent,
        ),
    )

    builder.add_node(
        "extract_invoice",
        monitored_node(
            "invoice_extraction",
            extraction_agent,
        ),
    )

    builder.add_edge(
        START,
        "process_document",
    )

    builder.add_conditional_edges(
        "process_document",
        route_document,
        {
            "extract": "extract_invoice",
            "stop": END,
        },
    )

    builder.add_edge("extract_invoice", END)

    return builder.compile()


document_graph = build_document_graph()
