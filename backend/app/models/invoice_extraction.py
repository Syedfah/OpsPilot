from datetime import datetime

from sqlalchemy import String, DateTime, ForeignKey, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.database.connection import Base


class InvoiceExtractionRecord(Base):
    __tablename__ = "invoice_extractions"

    extraction_id: Mapped[int] = mapped_column(
        primary_key=True
    )

    document_id: Mapped[int] = mapped_column(
        ForeignKey("documents.document_id"),
        nullable=False,
        index=True
    )

    extracted_data: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False
    )

    model_name: Mapped[str] = mapped_column(
        String(100),
        nullable=False
    )

    review_status: Mapped[str] = mapped_column(
        String(30),
        default="pending_review",
        nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )