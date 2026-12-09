
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.vendor import Vendor
from app.schemas.vendor import VendorCreate, VendorUpdate


def create_vendor(db: Session, vendor_data: VendorCreate) -> Vendor:
    vendor = Vendor(**vendor_data.model_dump())

    db.add(vendor)
    db.commit()
    db.refresh(vendor)

    return vendor


def get_vendor(db: Session, vendor_id: int) -> Vendor | None:
    return db.get(Vendor, vendor_id)


def get_vendors(
    db: Session,
    skip: int = 0,
    limit: int = 20
) -> list[Vendor]:
    statement = (
        select(Vendor)
        .order_by(Vendor.vendor_id)
        .offset(skip)
        .limit(limit)
    )

    return list(db.scalars(statement).all())


def update_vendor(
    db: Session,
    vendor: Vendor,
    vendor_data: VendorUpdate
) -> Vendor:
    update_data = vendor_data.model_dump(exclude_unset=True)

    for field, value in update_data.items():
        setattr(vendor, field, value)

    db.commit()
    db.refresh(vendor)

    return vendor


def deactivate_vendor(db: Session, vendor: Vendor) -> None:
    vendor.is_active = False

    db.commit()
