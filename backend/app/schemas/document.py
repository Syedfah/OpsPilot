from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict


DocumentType = Literal[
    "invoice",
    "purchase_order",
    "policy",
    "vendor_document"
]


class DocumentResponse(BaseModel):
    document_id: int
    original_filename: str
    document_type: DocumentType
    content_type: str
    file_size: int
    processing_status: str
    invoice_id: int | None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
    
class DocumentProcessingResponse(DocumentResponse):
    extracted_text: str | None = None
    error_message: str | None = None