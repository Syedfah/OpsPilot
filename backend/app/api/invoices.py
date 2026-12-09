
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.schemas.invoice import (
    InvoiceCreate,
    InvoiceUpdate,
    InvoiceResponse
)
from app.services import invoice_service
from app.services import purchase_order_service


router = APIRouter(
    prefix="/invoices",
    tags=["Invoices"]
)


@router.post(
    "/",
    response_model=InvoiceResponse,
    status_code=status.HTTP_201_CREATED
)
def create_invoice(
    invoice_data: InvoiceCreate,
    db: Session = Depends(get_db)
):
    vendor = purchase_order_service.get_active_vendor(
        db, invoice_data.vendor_id
    )

    if vendor is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Vendor does not exist or is inactive."
        )

    if invoice_data.po_id is not None:
        purchase_order = purchase_order_service.get_purchase_order(
            db, invoice_data.po_id
        )

        if purchase_order is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Purchase order not found."
            )

        if purchase_order.vendor_id != invoice_data.vendor_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invoice vendor does not match purchase order vendor."
            )

    try:
        return invoice_service.create_invoice(db, invoice_data)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A database constraint was violated."
        )


@router.get("/", response_model=list[InvoiceResponse])
def get_invoices(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db)
):
    return invoice_service.get_invoices(db, skip, limit)


@router.get("/{invoice_id}", response_model=InvoiceResponse)
def get_invoice(
    invoice_id: int,
    db: Session = Depends(get_db)
):
    invoice = invoice_service.get_invoice(db, invoice_id)

    if invoice is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Invoice not found."
        )

    return invoice


@router.put("/{invoice_id}", response_model=InvoiceResponse)
def update_invoice(
    invoice_id: int,
    invoice_data: InvoiceUpdate,
    db: Session = Depends(get_db)
):
    invoice = invoice_service.get_invoice(db, invoice_id)

    if invoice is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Invoice not found."
        )

    update_data = invoice_data.model_dump(exclude_unset=True)

    required_fields = {
        "invoice_number",
        "vendor_id",
        "invoice_date",
        "invoice_amount",
        "currency",
        "verification_status"
    }

    if any(
        field in update_data and update_data[field] is None
        for field in required_fields
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Required invoice fields cannot be null."
        )

    if "vendor_id" in update_data:
        vendor = purchase_order_service.get_active_vendor(
            db, update_data["vendor_id"]
        )

        if vendor is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Vendor does not exist or is inactive."
            )

    if "po_id" in update_data and update_data["po_id"] is not None:
        purchase_order = purchase_order_service.get_purchase_order(
            db, update_data["po_id"]
        )

        if purchase_order is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Purchase order not found."
            )

        vendor_id = update_data.get("vendor_id", invoice.vendor_id)

        if purchase_order.vendor_id != vendor_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invoice vendor does not match purchase order vendor."
            )

    try:
        return invoice_service.update_invoice(
            db, invoice, invoice_data
        )
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A database constraint was violated."
        )


@router.delete("/{invoice_id}")
def delete_invoice(
    invoice_id: int,
    db: Session = Depends(get_db)
):
    invoice = invoice_service.get_invoice(db, invoice_id)

    if invoice is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Invoice not found."
        )

    invoice_service.delete_invoice(db, invoice)

    return {"message": "Invoice deleted successfully."}
