from typing import Literal

from app.workflows.state import InvoiceWorkflowState


def route_after_document(
    state: InvoiceWorkflowState,
) -> Literal["extract", "report"]:

    if state.get("status") != "processing":
        return "report"

    return "extract"


def route_after_extraction(
    state: InvoiceWorkflowState,
) -> Literal["validate", "report"]:

    if state.get("status") != "processing":
        return "report"

    return "validate"


def route_after_validation(
    state: InvoiceWorkflowState,
) -> Literal["policy", "report"]:

    if state.get("status") != "processing":
        return "report"

    return "policy"
