
from datetime import date
from decimal import Decimal
from uuid import uuid4

import pytest

from sqlalchemy import select, func
from sqlalchemy.exc import IntegrityError

from app.database.connection import SessionLocal
from app.models.vendor import Vendor
from app.models.purchase_order import PurchaseOrder
from app.models.invoice import Invoice


@pytest.fixture
def db():
    session = SessionLocal()

    try:
        yield session
    finally:
        session.rollback()
        session.close()


@pytest.fixture
def test_data(db):
    suffix = uuid4().hex[:12]

    vendor = Vendor(
        vendor_name=f"Test Vendor {suffix}",
        is_active=True,
    )

    other_vendor = Vendor(
        vendor_name=f"Other Vendor {suffix}",
        is_active=True,
    )

    db.add_all([vendor, other_vendor])
    db.flush()

    po = PurchaseOrder(
        po_number=f"TEST-PO-{suffix}",
        vendor_id=vendor.vendor_id,
        order_date=date.today(),
        total_amount=Decimal("100000.00"),
        currency="INR",
        status="approved",
    )

    db.add(po)
    db.flush()

    return vendor, other_vendor, po


def create_invoice(db, po, amount, **overrides):
    data = {
        "invoice_number": f"TEST-INV-{uuid4().hex[:12]}",
        "vendor_id": po.vendor_id,
        "po_id": po.po_id,
        "invoice_date": date.today(),
        "invoice_amount": Decimal(str(amount)),
        "currency": po.currency,
        "verification_status": "pending",
    }

    data.update(overrides)

    invoice = Invoice(**data)

    db.add(invoice)
    db.flush()

    return invoice


def assert_constraint(db, operation, expected):
    with pytest.raises(IntegrityError) as error:
        with db.begin_nested():
            operation()
            db.flush()

    actual = error.value.orig.diag.constraint_name

    assert actual == expected


def billed_total(db, po_id):
    return db.scalar(
        select(
            func.coalesce(func.sum(Invoice.invoice_amount), 0)
        ).where(Invoice.po_id == po_id)
    )


def test_valid_full_invoice(db, test_data):
    _, _, po = test_data

    invoice = create_invoice(db, po, 100000)

    assert invoice.invoice_id is not None
    assert billed_total(db, po.po_id) == Decimal("100000")


def test_valid_partial_invoices(db, test_data):
    _, _, po = test_data

    create_invoice(db, po, 40000)
    create_invoice(db, po, 60000)

    assert billed_total(db, po.po_id) == Decimal("100000")


def test_single_invoice_overbilling(db, test_data):
    _, _, po = test_data

    assert_constraint(
        db,
        lambda: create_invoice(db, po, 100001),
        "ck_invoice_po_balance",
    )

    assert billed_total(db, po.po_id) == 0


def test_cumulative_overbilling(db, test_data):
    _, _, po = test_data

    create_invoice(db, po, 60000)

    assert_constraint(
        db,
        lambda: create_invoice(db, po, 50000),
        "ck_invoice_po_balance",
    )

    assert billed_total(db, po.po_id) == Decimal("60000")


def test_second_full_invoice_rejected(db, test_data):
    _, _, po = test_data

    create_invoice(db, po, 100000)

    assert_constraint(
        db,
        lambda: create_invoice(db, po, 100000),
        "ck_invoice_po_balance",
    )

    assert billed_total(db, po.po_id) == Decimal("100000")


@pytest.mark.parametrize("amount", [0, -100])
def test_invalid_invoice_amount(db, test_data, amount):
    _, _, po = test_data

    assert_constraint(
        db,
        lambda: create_invoice(db, po, amount),
        "ck_invoice_positive_amount",
    )


def test_vendor_mismatch(db, test_data):
    _, other_vendor, po = test_data

    assert_constraint(
        db,
        lambda: create_invoice(
            db,
            po,
            50000,
            vendor_id=other_vendor.vendor_id,
        ),
        "ck_invoice_po_vendor",
    )


def test_currency_mismatch(db, test_data):
    _, _, po = test_data

    assert_constraint(
        db,
        lambda: create_invoice(
            db,
            po,
            50000,
            currency="USD",
        ),
        "ck_invoice_po_currency",
    )


def test_cancelled_purchase_order(db, test_data):
    _, _, po = test_data

    po.status = "cancelled"
    db.flush()

    assert_constraint(
        db,
        lambda: create_invoice(db, po, 50000),
        "ck_invoice_po_status",
    )


def test_valid_invoice_update(db, test_data):
    _, _, po = test_data

    invoice = create_invoice(db, po, 40000)

    invoice.invoice_amount = Decimal("80000")
    db.flush()

    assert billed_total(db, po.po_id) == Decimal("80000")


def test_invoice_update_overbilling(db, test_data):
    _, _, po = test_data

    invoice = create_invoice(db, po, 40000)
    create_invoice(db, po, 50000)

    assert_constraint(
        db,
        lambda: setattr(
            invoice,
            "invoice_amount",
            Decimal("60000"),
        ),
        "ck_invoice_po_balance",
    )

    assert billed_total(db, po.po_id) == Decimal("90000")


def test_po_amount_reduction_rejected(db, test_data):
    _, _, po = test_data

    create_invoice(db, po, 80000)

    assert_constraint(
        db,
        lambda: setattr(
            po,
            "total_amount",
            Decimal("70000"),
        ),
        "ck_po_billed_amount",
    )

    assert po.total_amount == Decimal("100000")


def test_valid_po_amount_increase(db, test_data):
    _, _, po = test_data

    create_invoice(db, po, 100000)

    po.total_amount = Decimal("150000")
    db.flush()

    create_invoice(db, po, 50000)

    assert billed_total(db, po.po_id) == Decimal("150000")


def test_po_vendor_change_rejected(db, test_data):
    _, other_vendor, po = test_data

    create_invoice(db, po, 50000)

    assert_constraint(
        db,
        lambda: setattr(
            po,
            "vendor_id",
            other_vendor.vendor_id,
        ),
        "ck_po_invoice_consistency",
    )


def test_po_currency_change_rejected(db, test_data):
    _, _, po = test_data

    create_invoice(db, po, 50000)

    assert_constraint(
        db,
        lambda: setattr(po, "currency", "USD"),
        "ck_po_invoice_consistency",
    )
