
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.schemas.purchase_order import (
    PurchaseOrderCreate,
    PurchaseOrderUpdate,
    PurchaseOrderResponse
)
from app.services import purchase_order_service


router = APIRouter(
    prefix="/purchase-orders",
    tags=["Purchase Orders"]
)


@router.post(
    "/",
    response_model=PurchaseOrderResponse,
    status_code=status.HTTP_201_CREATED
)
def create_purchase_order(
    po_data: PurchaseOrderCreate,
    db: Session = Depends(get_db)
):
    vendor = purchase_order_service.get_active_vendor(
        db, po_data.vendor_id
    )

    if vendor is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Vendor does not exist or is inactive."
        )

    try:
        return purchase_order_service.create_purchase_order(db, po_data)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Purchase order number already exists."
        )


@router.get("/", response_model=list[PurchaseOrderResponse])
def get_purchase_orders(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db)
):
    return purchase_order_service.get_purchase_orders(db, skip, limit)


@router.get("/{po_id}", response_model=PurchaseOrderResponse)
def get_purchase_order(
    po_id: int,
    db: Session = Depends(get_db)
):
    purchase_order = purchase_order_service.get_purchase_order(db, po_id)

    if purchase_order is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Purchase order not found."
        )

    return purchase_order


@router.put("/{po_id}", response_model=PurchaseOrderResponse)
def update_purchase_order(
    po_id: int,
    po_data: PurchaseOrderUpdate,
    db: Session = Depends(get_db)
):
    purchase_order = purchase_order_service.get_purchase_order(db, po_id)

    if purchase_order is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Purchase order not found."
        )

    update_data = po_data.model_dump(exclude_unset=True)

    required_fields = {
        "po_number",
        "vendor_id",
        "order_date",
        "total_amount",
        "currency",
        "status"
    }

    if any(
        field in update_data and update_data[field] is None
        for field in required_fields
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Required purchase order fields cannot be null."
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

    try:
        return purchase_order_service.update_purchase_order(
            db, purchase_order, po_data
        )
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Purchase order number already exists or a database constraint was violated."
        )


@router.delete("/{po_id}")
def cancel_purchase_order(
    po_id: int,
    db: Session = Depends(get_db)
):
    purchase_order = purchase_order_service.get_purchase_order(db, po_id)

    if purchase_order is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Purchase order not found."
        )

    if purchase_order.status == "cancelled":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Purchase order is already cancelled."
        )

    purchase_order_service.cancel_purchase_order(db, purchase_order)

    return {"message": "Purchase order cancelled successfully."}

