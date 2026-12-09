
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.purchase_order import PurchaseOrder
from app.models.vendor import Vendor
from app.schemas.purchase_order import PurchaseOrderCreate, PurchaseOrderUpdate


def create_purchase_order(
    db: Session,
    po_data: PurchaseOrderCreate
) -> PurchaseOrder:
    purchase_order = PurchaseOrder(**po_data.model_dump())

    db.add(purchase_order)
    db.commit()
    db.refresh(purchase_order)

    return purchase_order


def get_purchase_order(
    db: Session,
    po_id: int
) -> PurchaseOrder | None:
    return db.get(PurchaseOrder, po_id)


def get_purchase_orders(
    db: Session,
    skip: int = 0,
    limit: int = 20
) -> list[PurchaseOrder]:
    statement = (
        select(PurchaseOrder)
        .order_by(PurchaseOrder.po_id)
        .offset(skip)
        .limit(limit)
    )

    return list(db.scalars(statement).all())


def update_purchase_order(
    db: Session,
    purchase_order: PurchaseOrder,
    po_data: PurchaseOrderUpdate
) -> PurchaseOrder:
    update_data = po_data.model_dump(exclude_unset=True)

    for field, value in update_data.items():
        setattr(purchase_order, field, value)

    db.commit()
    db.refresh(purchase_order)

    return purchase_order


def cancel_purchase_order(
    db: Session,
    purchase_order: PurchaseOrder
) -> None:
    purchase_order.status = "cancelled"
    db.commit()


def get_active_vendor(
    db: Session,
    vendor_id: int
) -> Vendor | None:
    statement = select(Vendor).where(
        Vendor.vendor_id == vendor_id,
        Vendor.is_active.is_(True)
    )

    return db.scalar(statement)
