from typing import Literal

from pydantic import BaseModel


class PolicyIngestionResponse(BaseModel):

    document_id: int
    filename: str
    chunks_indexed: int

    status: Literal[
        "indexed",
        "already_indexed"
    ]

from pydantic import Field


class PolicySource(BaseModel):

    source_id: str
    document_id: int
    filename: str
    page_number: int
    chunk_index: int
    content: str
    distance: float
    similarity: float


class PolicySearchRequest(BaseModel):

    question: str = Field(min_length=1, max_length=2000)
    top_k: int = Field(default=5, ge=1, le=20)
    document_id: int | None = Field(default=None, gt=0)


class PolicySearchResponse(BaseModel):

    question: str
    total_results: int
    sources: list[PolicySource]


class PolicyAnswerOutput(BaseModel):

    answer: str
    status: Literal[
        "answered",
        "insufficient_evidence"
    ]
    source_ids: list[str] = Field(default_factory=list)


class PolicyAnswerResponse(BaseModel):

    question: str
    answer: str
    status: Literal[
        "answered",
        "insufficient_evidence"
    ]
    sources: list[PolicySource] = Field(default_factory=list)

class InvoicePolicyRequest(BaseModel):

    document_id: int | None = Field(default=None, gt=0)
    top_k: int = Field(default=5, ge=1, le=20)


class InvoicePolicyResponse(BaseModel):

    invoice_id: int
    invoice_number: str
    invoice_amount: str
    currency: str
    verification_status: str
    recommendation: str
    status: Literal["answered", "insufficient_evidence"]
    payment_authorized: Literal[False] = False
    advisory_only: Literal[True] = True
    sources: list[PolicySource] = Field(default_factory=list)
