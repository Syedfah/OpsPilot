from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.validation_history import ValidationHistory


def create_validation_history(
    db: Session,
    validation_result: dict
) -> ValidationHistory:
    history = ValidationHistory(
        invoice_id=validation_result["invoice_id"],
        purchase_order_id=validation_result.get("purchase_order_id"),
        status=validation_result["status"],
        checks=validation_result["checks"],
        issues=validation_result["issues"]
    )

    db.add(history)
    db.flush()

    return history


def get_validation_history(
    db: Session,
    invoice_id: int,
    skip: int = 0,
    limit: int = 20
) -> list[ValidationHistory]:
    statement = (
        select(ValidationHistory)
        .where(ValidationHistory.invoice_id == invoice_id)
        .order_by(
            ValidationHistory.created_at.desc(),
            ValidationHistory.validation_id.desc()
        )
        .offset(skip)
        .limit(limit)
    )

    return list(db.scalars(statement).all())