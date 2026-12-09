from typing import TypedDict, Literal, Annotated
from operator import add


class InvoiceWorkflowState(TypedDict, total=False):

    document_id: int
    policy_document_id: int | None

    document_text: str
    extraction_id: int
    extracted_data: dict

    validation_result: dict
    policy_result: dict

    status: Literal[
        "pending",
        "processing",
        "needs_review",
        "failed",
        "completed",
    ]

    current_step: str

    completed_steps: Annotated[list[str], add]
    errors: Annotated[list[str], add]

    final_report: dict
    payment_authorized: bool
