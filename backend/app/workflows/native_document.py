import operator

from typing import TypedDict, Annotated

from langgraph.graph import StateGraph, START, END

from app.agents.document_agent import document_agent
from app.agents.extraction_agent import extraction_agent

from app.workflows.monitoring import monitored_node


class DocumentOutput(TypedDict, total=False):

    document_text: str
    extraction_id: int
    extracted_data: dict
    status: str
    current_step: str

    completed_steps: Annotated[list[str], operator.add]
    errors: Annotated[list[str], operator.add]
    node_metrics: Annotated[list[dict], operator.add]


class DocumentState(DocumentOutput, total=False):

    workflow_id: str
    document_id: int


class DocumentInput(TypedDict):

    workflow_id: str
    document_id: int


def route_document(state: DocumentState):

    if state.get("status") == "processing":

        return "extract"

    return "stop"


def build_native_document():

    builder = StateGraph(
        DocumentState,
        input_schema=DocumentInput,
        output_schema=DocumentOutput,
    )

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
