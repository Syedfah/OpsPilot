from datetime import date, datetime, timezone

import pytest

from app.core.business_time import business_today
from app.schemas.invoice_extraction import InvoiceExtraction
from app.services import extraction_validation_service as service


def test_india_midnight_boundary(monkeypatch):

    monkeypatch.setenv(
        "OPSPILOT_BUSINESS_TIMEZONE",
        "Asia/Kolkata",
    )

    instant = datetime(
        2026, 12, 5, 19, 30,
        tzinfo=timezone.utc,
    )

    assert business_today(instant) == date(2026, 12, 6)


def test_before_india_midnight(monkeypatch):

    monkeypatch.setenv(
        "OPSPILOT_BUSINESS_TIMEZONE",
        "Asia/Kolkata",
    )

    instant = datetime(
        2026, 12, 5, 18, 29,
        tzinfo=timezone.utc,
    )

    assert business_today(instant) == date(2026, 12, 5)


def test_configurable_utc_timezone(monkeypatch):

    monkeypatch.setenv(
        "OPSPILOT_BUSINESS_TIMEZONE",
        "UTC",
    )

    instant = datetime(
        2026, 12, 5, 19, 30,
        tzinfo=timezone.utc,
    )

    assert business_today(instant) == date(2026, 12, 5)


def test_naive_datetime_rejected():

    with pytest.raises(ValueError):

        business_today(
            datetime(2026, 12, 5, 19, 30)
        )


@pytest.mark.parametrize(
    "invoice_date,expected",
    [
        ("2026-12-05", True),
        ("2026-12-06", True),
        ("2026-12-07", False),
    ],
)
def test_invoice_business_date(
    monkeypatch,
    invoice_date,
    expected,
):

    monkeypatch.setattr(
        service,
        "business_today",
        lambda: date(2026, 12, 6),
    )

    data = InvoiceExtraction.model_validate({
        "invoice_number": "TIMEZONE-TEST",
        "vendor_name": "Demo Vendor",
        "vendor_tax_id": "DEMO-TAX-ID",
        "purchase_order_number": "DEMO-PO",
        "invoice_date": invoice_date,
        "due_date": "2027-01-05",
        "invoice_amount": "75000.00",
        "currency": "INR",
    })

    checks, errors = service.validate_field_values(data)

    check = next(
        item for item in checks
        if item.field == "invoice_date"
    )

    assert check.passed == expected

    assert (
        "Invoice date cannot be in the future." in errors
    ) == (not expected)
