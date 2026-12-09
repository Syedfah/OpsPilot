from datetime import datetime, timezone

from sqlalchemy import (
    String,
    Integer,
    DateTime,
    CheckConstraint,
)

from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.database.connection import Base


def utc_now():
    return datetime.now(timezone.utc)


class BackgroundTask(Base):

    __tablename__ = "background_tasks"

    task_id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
    )

    workflow_id: Mapped[str] = mapped_column(
        String(100),
        unique=True,
        nullable=False,
    )

    requested_by: Mapped[str] = mapped_column(
        String(100),
        index=True,
        nullable=False,
    )

    status: Mapped[str] = mapped_column(
        String(30),
        index=True,
        default="queued",
        nullable=False,
    )

    payload: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
    )

    result: Mapped[dict | None] = mapped_column(
        JSONB,
        nullable=True,
    )

    attempts: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
    )

    error: Mapped[str | None] = mapped_column(
        String(500),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        onupdate=utc_now,
        nullable=False,
    )

    __table_args__ = (
        CheckConstraint(
            "status IN ('queued', 'running', 'completed', "
            "'failed', 'needs_reconciliation')",
            name="ck_background_task_status",
        ),
        CheckConstraint(
            "attempts >= 0",
            name="ck_background_task_attempts",
        ),
    )
