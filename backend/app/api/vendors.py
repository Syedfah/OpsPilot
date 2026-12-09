
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.schemas.vendor import VendorCreate, VendorUpdate, VendorResponse
from app.services import vendor_service


router = APIRouter(prefix="/vendors", tags=["Vendors"])


@router.post(
    "/",
    response_model=VendorResponse,
    status_code=status.HTTP_201_CREATED
)
def create_vendor(
    vendor_data: VendorCreate,
    db: Session = Depends(get_db)
):
    try:
        return vendor_service.create_vendor(db, vendor_data)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A vendor with this email or tax ID already exists."
        )


@router.get("/", response_model=list[VendorResponse])
def get_vendors(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db)
):
    return vendor_service.get_vendors(db, skip, limit)


@router.get("/{vendor_id}", response_model=VendorResponse)
def get_vendor(vendor_id: int, db: Session = Depends(get_db)):
    vendor = vendor_service.get_vendor(db, vendor_id)

    if vendor is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Vendor not found."
        )

    return vendor


@router.put("/{vendor_id}", response_model=VendorResponse)
def update_vendor(
    vendor_id: int,
    vendor_data: VendorUpdate,
    db: Session = Depends(get_db)
):
    vendor = vendor_service.get_vendor(db, vendor_id)

    if vendor is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Vendor not found."
        )

    try:
        return vendor_service.update_vendor(db, vendor, vendor_data)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A vendor with this email or tax ID already exists."
        )


@router.delete("/{vendor_id}")
def deactivate_vendor(
    vendor_id: int,
    db: Session = Depends(get_db)
):
    vendor = vendor_service.get_vendor(db, vendor_id)

    if vendor is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Vendor not found."
        )

    if not vendor.is_active:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Vendor is already inactive."
        )

    vendor_service.deactivate_vendor(db, vendor)

    return {"message": "Vendor deactivated successfully."}
