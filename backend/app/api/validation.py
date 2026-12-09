from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.schemas.validation import (
    ValidationResponse,
    ValidationHistoryResponse
)
from app.services.validation_service import validate_invoice
from app.services.validation_history_service import get_validation_history
from app.services.invoice_service import get_invoice


router = APIRouter(
    prefix="/validation",
    tags=["Invoice Validation"]
)


@router.post(
    "/invoices/{invoice_id}",
    response_model=ValidationResponse
)
def validate_invoice_endpoint(
    invoice_id: int,
    db: Session = Depends(get_db)
):
    try:
        return validate_invoice(db, invoice_id)

    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error)
        )


@router.get(
    "/invoices/{invoice_id}/history",
    response_model=list[ValidationHistoryResponse]
)
def get_invoice_validation_history(
    invoice_id: int,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db)
):
    invoice = get_invoice(db, invoice_id)

    if invoice is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Invoice not found."
        )

    return get_validation_history(
        db,
        invoice_id,
        skip,
        limit
    )