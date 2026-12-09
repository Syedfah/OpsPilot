from app.core.business_time import business_today
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from app.models.purchase_order import PurchaseOrder
from app.models.vendor import Vendor
from app.models.invoice import Invoice
from app.schemas.extraction_validation import (
    ExtractionValidationResponse
)

from app.services.invoice_extraction_record_service import (
    get_invoice_extraction
)

from datetime import date
from app.schemas.invoice_extraction import InvoiceExtraction
from app.schemas.extraction_validation import (
    ExtractionValidationCheck
)


REQUIRED_FIELDS = {
    "invoice_number": "Invoice number",
    "vendor_name": "Vendor name",
    "purchase_order_number": "Purchase order number",
    "invoice_date": "Invoice date",
    "invoice_amount": "Invoice amount",
    "currency": "Currency"
}

OPTIONAL_FIELDS = {
    "vendor_tax_id": "Vendor tax ID",
    "due_date": "Due date"
}


def is_missing(value) -> bool:
    return value is None or (
        isinstance(value, str) and not value.strip()
    )


def validate_required_fields(
    extracted_data: InvoiceExtraction
) -> tuple[list[ExtractionValidationCheck], list[str], list[str]]:

    checks = []
    errors = []
    warnings = []

    for field, label in REQUIRED_FIELDS.items():
        value = getattr(extracted_data, field)
        passed = not is_missing(value)

        message = (
            f"{label} is available."
            if passed
            else f"{label} is missing."
        )

        checks.append(
            ExtractionValidationCheck(
                field=field,
                passed=passed,
                message=message
            )
        )

        if not passed:
            errors.append(message)

    for field, label in OPTIONAL_FIELDS.items():
        value = getattr(extracted_data, field)

        if is_missing(value):
            warnings.append(f"{label} is missing.")

    return checks, errors, warnings

SUPPORTED_CURRENCIES = {
    "INR", "USD", "EUR", "GBP", "AED",
    "SAR", "SGD", "JPY", "CAD", "AUD"
}


def validate_field_values(
    extracted_data: InvoiceExtraction
) -> tuple[list[ExtractionValidationCheck], list[str]]:

    checks = []
    errors = []

    def add_check(field: str, passed: bool, message: str):
        checks.append(
            ExtractionValidationCheck(
                field=field,
                passed=passed,
                message=message
            )
        )

        if not passed:
            errors.append(message)

    amount = extracted_data.invoice_amount

    if amount is not None:
        passed = amount.is_finite() and amount > 0

        add_check(
            "invoice_amount",
            passed,
            "Invoice amount is valid."
            if passed
            else "Invoice amount must be finite and greater than zero."
        )

    currency = extracted_data.currency

    if not is_missing(currency):
        passed = currency in SUPPORTED_CURRENCIES

        add_check(
            "currency",
            passed,
            "Currency is supported."
            if passed
            else "Unsupported currency."
        )

    invoice_date = extracted_data.invoice_date

    if invoice_date is not None:
        passed = invoice_date <= business_today()

        add_check(
            "invoice_date",
            passed,
            "Invoice date is valid."
            if passed
            else "Invoice date cannot be in the future."
        )

    due_date = extracted_data.due_date

    if invoice_date is not None and due_date is not None:
        passed = due_date >= invoice_date

        add_check(
            "due_date",
            passed,
            "Due date is valid."
            if passed
            else "Due date cannot be earlier than invoice date."
        )

    return checks, errors

def validate_vendor(
    db: Session,
    extracted_data: InvoiceExtraction
) -> tuple[Vendor | None, list[ExtractionValidationCheck], list[str]]:

    checks = []
    errors = []

    vendor_name = extracted_data.vendor_name
    vendor_tax_id = extracted_data.vendor_tax_id

    def add_check(field: str, passed: bool, message: str):
        checks.append(
            ExtractionValidationCheck(
                field=field,
                passed=passed,
                message=message
            )
        )

        if not passed:
            errors.append(message)

    if is_missing(vendor_name):
        add_check(
            "vendor_name",
            False,
            "Vendor name is missing."
        )
        return None, checks, errors

    if not is_missing(vendor_tax_id):
        statement = select(Vendor).where(
            func.upper(func.trim(Vendor.tax_id))
            == vendor_tax_id.strip().upper()
        )
    else:
        statement = select(Vendor).where(
            func.lower(func.trim(Vendor.vendor_name))
            == vendor_name.strip().lower()
        )

    vendors = list(db.scalars(statement).all())

    if not vendors:
        add_check(
            "vendor",
            False,
            "Vendor not found in the database."
        )
        return None, checks, errors

    if len(vendors) > 1:
        add_check(
            "vendor",
            False,
            "Multiple matching vendors found."
        )
        return None, checks, errors

    vendor = vendors[0]

    add_check(
        "vendor",
        True,
        "Vendor found in the database."
    )

    name_matches = (
        vendor.vendor_name.strip().casefold()
        == vendor_name.strip().casefold()
    )

    add_check(
        "vendor_name",
        name_matches,
        "Vendor name matches."
        if name_matches
        else "Vendor name does not match the database."
    )

    add_check(
        "vendor_status",
        vendor.is_active,
        "Vendor is active."
        if vendor.is_active
        else "Vendor is inactive."
    )

    return vendor if not errors else None, checks, errors


def validate_purchase_order(
    db: Session,
    extracted_data: InvoiceExtraction,
    vendor: Vendor | None
) -> tuple[
    PurchaseOrder | None,
    list[ExtractionValidationCheck],
    list[str]
]:

    checks = []
    errors = []

    def add_check(field: str, passed: bool, message: str):
        checks.append(
            ExtractionValidationCheck(
                field=field,
                passed=passed,
                message=message
            )
        )

        if not passed:
            errors.append(message)

    po_number = extracted_data.purchase_order_number

    if is_missing(po_number):
        add_check(
            "purchase_order_number",
            False,
            "Purchase order number is missing."
        )
        return None, checks, errors

    statement = select(PurchaseOrder).where(
        PurchaseOrder.po_number == po_number.strip()
    )

    purchase_order = db.scalars(statement).one_or_none()

    if purchase_order is None:
        add_check(
            "purchase_order_number",
            False,
            "Purchase order not found in the database."
        )
        return None, checks, errors

    add_check(
        "purchase_order_number",
        True,
        "Purchase order found in the database."
    )

    vendor_matches = (
        vendor is not None
        and purchase_order.vendor_id == vendor.vendor_id
    )

    add_check(
        "vendor_id",
        vendor_matches,
        "Purchase order vendor matches."
        if vendor_matches
        else "Purchase order vendor could not be matched."
    )

    amount_matches = (
        extracted_data.invoice_amount
        == purchase_order.total_amount
    )

    add_check(
        "invoice_amount",
        amount_matches,
        "Invoice amount matches the purchase order."
        if amount_matches
        else "Invoice amount does not match the purchase order."
    )

    currency_matches = (
        extracted_data.currency == purchase_order.currency
    )

    add_check(
        "currency",
        currency_matches,
        "Invoice currency matches the purchase order."
        if currency_matches
        else "Invoice currency does not match the purchase order."
    )

    status_valid = (
        purchase_order.status.strip().lower() != "cancelled"
    )

    add_check(
        "purchase_order_status",
        status_valid,
        "Purchase order is not cancelled."
        if status_valid
        else "Purchase order is cancelled."
    )

    date_valid = (
        extracted_data.invoice_date is not None
        and extracted_data.invoice_date
        >= purchase_order.order_date
    )

    add_check(
        "invoice_date",
        date_valid,
        "Invoice date is consistent with the purchase order."
        if date_valid
        else "Invoice date is missing or earlier than the purchase order."
    )

    return purchase_order if not errors else None, checks, errors

def validate_duplicate_invoice(
    db: Session,
    extracted_data: InvoiceExtraction,
    vendor: Vendor | None
) -> tuple[list[ExtractionValidationCheck], list[str]]:

    checks = []
    errors = []

    invoice_number = extracted_data.invoice_number

    if is_missing(invoice_number) or vendor is None:
        message = (
            "Duplicate check requires an invoice number "
            "and a matched vendor."
        )

        checks.append(
            ExtractionValidationCheck(
                field="duplicate_invoice",
                passed=False,
                message=message
            )
        )

        errors.append(message)
        return checks, errors

    statement = select(Invoice.invoice_id).where(
        Invoice.vendor_id == vendor.vendor_id,
        func.lower(func.trim(Invoice.invoice_number))
        == invoice_number.strip().lower()
    ).limit(1)

    existing_invoice_id = db.scalar(statement)

    passed = existing_invoice_id is None

    message = (
        "No duplicate invoice found."
        if passed
        else "An invoice with this number already exists for this vendor."
    )

    checks.append(
        ExtractionValidationCheck(
            field="duplicate_invoice",
            passed=passed,
            message=message
        )
    )

    if not passed:
        errors.append(message)

    return checks, errors

def validate_invoice_extraction(
    db: Session,
    extraction_id: int
) -> ExtractionValidationResponse:

    record = get_invoice_extraction(db, extraction_id)

    if record is None:
        raise ValueError("Invoice extraction record not found.")

    extracted_data = InvoiceExtraction.model_validate(
        record.extracted_data
    )

    all_checks = []
    all_errors = []
    all_warnings = []

    checks, errors, warnings = validate_required_fields(
        extracted_data
    )

    all_checks.extend(checks)
    all_errors.extend(errors)
    all_warnings.extend(warnings)

    checks, errors = validate_field_values(extracted_data)

    all_checks.extend(checks)
    all_errors.extend(errors)

    vendor, checks, errors = validate_vendor(
        db, extracted_data
    )

    all_checks.extend(checks)
    all_errors.extend(errors)

    purchase_order, checks, errors = validate_purchase_order(
        db, extracted_data, vendor
    )

    all_checks.extend(checks)
    all_errors.extend(errors)

    checks, errors = validate_duplicate_invoice(
        db, extracted_data, vendor
    )

    all_checks.extend(checks)
    all_errors.extend(errors)

    validation_status = (
        "needs_review" if all_errors else "valid"
    )

    return ExtractionValidationResponse(
            extraction_id=record.extraction_id,
            document_id=record.document_id,
            vendor_id=vendor.vendor_id if vendor else None,
            purchase_order_id=(
            purchase_order.po_id if purchase_order else None
        ),
        status=validation_status,
        checks=all_checks,
        errors=all_errors,
        warnings=all_warnings
    )