
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import httpx
import pytest

from fastapi.testclient import TestClient
from groq import (
    AuthenticationError,
    RateLimitError,
    APITimeoutError,
    APIConnectionError,
    APIStatusError,
)
from langchain_core.exceptions import OutputParserException
from langchain_core.runnables import RunnableLambda
from pydantic import ValidationError

from app.main import app
from app.database.session import get_db
from app.schemas.invoice_extraction import InvoiceExtraction

from app.services import invoice_extraction_service as extraction
from app.services import invoice_registration_service as registration
from app.services import invoice_extraction_record_service as records


DOCUMENT_API = "app.api.documents"
BASE_URL = "/api/v1/documents"

SAMPLE_TEXT = """
Invoice Number: INV-TEST-001
Vendor: Global Office Supplies
Purchase Order: PO-2026-001
Invoice Date: 2026-12-01
Total Amount: INR 125000
"""


@pytest.fixture
def db():
    return MagicMock()


@pytest.fixture
def client(db):
    app.dependency_overrides[get_db] = lambda: db

    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.pop(get_db, None)


def make_document(
    document_type="invoice",
    processing_status="completed",
    extracted_text=SAMPLE_TEXT,
    invoice_id=None,
):
    return SimpleNamespace(
        document_id=100,
        document_type=document_type,
        processing_status=processing_status,
        extracted_text=extracted_text,
        invoice_id=invoice_id,
        file_path="invoices/test.pdf",
    )


# ---------------------------------------
# 1. Document extraction API restrictions
# ---------------------------------------

@pytest.mark.parametrize(
    "document, expected_status",
    [
        (None, 404),
        (make_document(document_type="policy"), 400),
        (make_document(document_type="purchase_order"), 400),
        (make_document(document_type="vendor_document"), 400),
        (make_document(processing_status="failed"), 409),
        (make_document(processing_status="uploaded"), 409),
        (make_document(processing_status="processing"), 409),
        (make_document(extracted_text=None), 409),
        (make_document(extracted_text=""), 409),
    ],
)
def test_extraction_document_restrictions(
    client, document, expected_status
):
    with (
        patch(
            f"{DOCUMENT_API}.get_document",
            return_value=document,
        ),
        patch(
            f"{DOCUMENT_API}.extract_invoice_information"
        ) as mock_extract,
        patch(
            f"{DOCUMENT_API}.save_invoice_extraction"
        ) as mock_save,
    ):
        response = client.post(
            f"{BASE_URL}/100/extract-invoice"
        )

        assert response.status_code == expected_status
        assert "detail" in response.json()

        mock_extract.assert_not_called()
        mock_save.assert_not_called()


# ---------------------------------------
# 2. Input text validation
# ---------------------------------------

@pytest.mark.parametrize("text", ["", " ", "\n\t"])
def test_empty_invoice_text(text):
    with patch.object(extraction, "get_llm") as mock_llm:
        with pytest.raises(
            ValueError,
            match="Invoice text cannot be empty",
        ):
            extraction.extract_invoice_information(text)

        mock_llm.assert_not_called()


def test_oversized_invoice_text():
    text = "A" * (
        extraction.MAX_INVOICE_TEXT_LENGTH + 1
    )

    with patch.object(extraction, "get_llm") as mock_llm:
        with pytest.raises(
            ValueError,
            match="Invoice text exceeds the allowed length",
        ):
            extraction.extract_invoice_information(text)

        mock_llm.assert_not_called()


def test_maximum_allowed_text_length():
    text = "A" * extraction.MAX_INVOICE_TEXT_LENGTH
    expected = InvoiceExtraction(invoice_number="TEST-001")

    with patch.object(extraction, "get_llm") as mock_llm:
        mock_llm.return_value.with_structured_output.return_value = (
            RunnableLambda(lambda _: expected)
        )

        result = extraction.extract_invoice_information(text)

        assert result == expected
        mock_llm.assert_called_once()


# ---------------------------------------
# 3. Simulated Groq failures
# ---------------------------------------

def make_provider_error(error_type, status_code=None):
    request = httpx.Request(
        "POST",
        "https://api.groq.com/openai/v1/chat/completions",
    )

    if status_code is None:
        return error_type(request=request)

    response = httpx.Response(
        status_code,
        request=request,
    )

    return error_type(
        "Simulated provider error",
        response=response,
        body=None,
    )


@pytest.mark.parametrize(
    "error_type, status_code, expected_message",
    [
        (
            AuthenticationError,
            401,
            "AI service authentication failed.",
        ),
        (
            RateLimitError,
            429,
            "AI service rate limit exceeded. Try again later.",
        ),
        (
            APITimeoutError,
            None,
            "AI extraction request timed out.",
        ),
        (
            APIConnectionError,
            None,
            "Unable to connect to the AI service.",
        ),
        (
            APIStatusError,
            500,
            "AI service request failed.",
        ),
    ],
)
def test_provider_error_handling(
    error_type, status_code, expected_message
):
    provider_error = make_provider_error(
        error_type, status_code
    )

    def failing_llm(_):
        raise provider_error

    with patch.object(extraction, "get_llm") as mock_llm:
        mock_llm.return_value.with_structured_output.return_value = (
            RunnableLambda(failing_llm)
        )

        with pytest.raises(
            extraction.InvoiceExtractionError
        ) as error:
            extraction.extract_invoice_information(
                SAMPLE_TEXT
            )

        assert str(error.value) == expected_message


# ---------------------------------------
# 4. Invalid structured LLM responses
# ---------------------------------------

@pytest.mark.parametrize(
    "invalid_result",
    [
        None,
        "Invalid response",
        {"unexpected": "value"},
        [],
    ],
)
def test_invalid_structured_response(invalid_result):
    with patch.object(extraction, "get_llm") as mock_llm:
        mock_llm.return_value.with_structured_output.return_value = (
            RunnableLambda(lambda _: invalid_result)
        )

        with pytest.raises(
            extraction.InvoiceExtractionError,
            match="Invalid invoice extraction response",
        ):
            extraction.extract_invoice_information(
                SAMPLE_TEXT
            )


def test_output_parser_failure():
    def failing_parser(_):
        raise OutputParserException(
            "Simulated parsing failure"
        )

    with patch.object(extraction, "get_llm") as mock_llm:
        mock_llm.return_value.with_structured_output.return_value = (
            RunnableLambda(failing_parser)
        )

        with pytest.raises(
            extraction.InvoiceExtractionError,
            match="AI returned invalid invoice information",
        ):
            extraction.extract_invoice_information(
                SAMPLE_TEXT
            )


def test_pydantic_validation_failure():
    def invalid_schema(_):
        return InvoiceExtraction(
            invoice_amount="not-a-number"
        )

    with patch.object(extraction, "get_llm") as mock_llm:
        mock_llm.return_value.with_structured_output.return_value = (
            RunnableLambda(invalid_schema)
        )

        with pytest.raises(
            extraction.InvoiceExtractionError,
            match="AI returned invalid invoice information",
        ):
            extraction.extract_invoice_information(
                SAMPLE_TEXT
            )


# ---------------------------------------
# 5. Successful mocked extraction
# ---------------------------------------

def test_successful_structured_extraction():
    expected = InvoiceExtraction(
        invoice_number="INV-TEST-001",
        vendor_name="Global Office Supplies",
        purchase_order_number="PO-2026-001",
        invoice_date="2026-12-01",
        invoice_amount="125000.00",
        currency="INR",
    )

    with patch.object(extraction, "get_llm") as mock_llm:
        mock_llm.return_value.with_structured_output.return_value = (
            RunnableLambda(lambda _: expected)
        )

        result = extraction.extract_invoice_information(
            SAMPLE_TEXT
        )

        assert isinstance(result, InvoiceExtraction)
        assert result == expected


# ---------------------------------------
# 6. Extraction API error handling
# ---------------------------------------

@pytest.mark.parametrize(
    "exception, expected_status",
    [
        (ValueError("Invalid invoice text."), 400),
        (
            extraction.InvoiceExtractionError(
                "AI service authentication failed."
            ),
            502,
        ),
        (
            extraction.InvoiceExtractionError(
                "AI service rate limit exceeded."
            ),
            502,
        ),
        (
            extraction.InvoiceExtractionError(
                "AI extraction request timed out."
            ),
            502,
        ),
    ],
)
def test_extraction_api_failure(
    client, db, exception, expected_status
):
    with (
        patch(
            f"{DOCUMENT_API}.get_document",
            return_value=make_document(),
        ),
        patch(
            f"{DOCUMENT_API}.extract_invoice_information",
            side_effect=exception,
        ),
        patch(
            f"{DOCUMENT_API}.save_invoice_extraction"
        ) as mock_save,
    ):
        response = client.post(
            f"{BASE_URL}/100/extract-invoice"
        )

        assert response.status_code == expected_status
        assert response.json()["detail"] == str(exception)

        db.rollback.assert_called_once()
        mock_save.assert_not_called()


def test_successful_extraction_api(client):
    data = InvoiceExtraction(
        invoice_number="INV-TEST-001",
        currency="INR",
    )

    saved_record = SimpleNamespace(
        extraction_id=500,
        document_id=100,
        extracted_data=data.model_dump(mode="json"),
        model_name="mock-model",
        review_status="pending_review",
        created_at=datetime.now(timezone.utc),
    )

    with (
        patch(
            f"{DOCUMENT_API}.get_document",
            return_value=make_document(),
        ),
        patch(
            f"{DOCUMENT_API}.extract_invoice_information",
            return_value=data,
        ),
        patch(
            f"{DOCUMENT_API}.save_invoice_extraction",
            return_value=saved_record,
        ) as mock_save,
    ):
        response = client.post(
            f"{BASE_URL}/100/extract-invoice"
        )

        assert response.status_code == 201
        assert response.json()["extraction_id"] == 500
        assert response.json()["document_id"] == 100

        mock_save.assert_called_once()


# ---------------------------------------
# 7. Extraction persistence behaviour
# ---------------------------------------

def test_extraction_record_save(db):
    data = InvoiceExtraction(
        invoice_number="INV-TEST-001",
        invoice_amount="125000.00",
        currency="INR",
    )

    record = records.save_invoice_extraction(
        db=db,
        document_id=100,
        extracted_data=data,
    )

    assert record.document_id == 100
    assert record.extracted_data == data.model_dump(
        mode="json"
    )
    assert record.review_status == "pending_review"

    db.add.assert_called_once_with(record)
    db.flush.assert_called_once()
    db.refresh.assert_called_once_with(record)
    db.commit.assert_called_once()
    db.rollback.assert_not_called()


def test_extraction_record_rollback(db):
    db.commit.side_effect = RuntimeError(
        "Simulated commit failure"
    )

    with pytest.raises(
        RuntimeError,
        match="Simulated commit failure",
    ):
        records.save_invoice_extraction(
            db=db,
            document_id=100,
            extracted_data=InvoiceExtraction(
                invoice_number="INV-TEST-001"
            ),
        )

    db.rollback.assert_called_once()


# ---------------------------------------
# 8. Invalid invoice registration
# ---------------------------------------

def test_registration_missing_extraction(db):
    db.get.return_value = None

    with pytest.raises(
        registration.InvoiceRegistrationNotFoundError,
        match="Invoice extraction record not found",
    ):
        registration.register_invoice_from_extraction(
            db, 999999
        )

    db.rollback.assert_called_once()
    db.add.assert_not_called()
    db.commit.assert_not_called()


@pytest.mark.parametrize(
    "document, expected_error, expected_message",
    [
        (
            None,
            registration.InvoiceRegistrationNotFoundError,
            "Original document not found",
        ),
        (
            make_document(document_type="policy"),
            registration.InvoiceRegistrationError,
            "Only invoice documents can be registered",
        ),
        (
            make_document(processing_status="failed"),
            registration.InvoiceRegistrationError,
            "Document processing is not completed",
        ),
        (
            make_document(invoice_id=50),
            registration.InvoiceRegistrationError,
            "This document is already linked to an invoice",
        ),
    ],
)
def test_invalid_registration_document(
    db, document, expected_error, expected_message
):
    db.get.return_value = SimpleNamespace(
        extraction_id=1,
        document_id=100,
    )

    db.scalars.return_value.one_or_none.return_value = (
        document
    )

    with pytest.raises(
        expected_error,
        match=expected_message,
    ):
        registration.register_invoice_from_extraction(
            db, 1
        )

    db.rollback.assert_called_once()
    db.add.assert_not_called()
    db.commit.assert_not_called()


@pytest.mark.parametrize(
    "validation_result, expected_message",
    [
        (
            SimpleNamespace(
                status="needs_review",
                errors=["Invoice amount mismatch."],
            ),
            "Invoice validation failed",
        ),
        (
            SimpleNamespace(
                status="valid",
                vendor_id=None,
                purchase_order_id=1,
            ),
            "Vendor or purchase order could not be matched",
        ),
        (
            SimpleNamespace(
                status="valid",
                vendor_id=2,
                purchase_order_id=None,
            ),
            "Vendor or purchase order could not be matched",
        ),
    ],
)
def test_registration_validation_failure(
    db, validation_result, expected_message
):
    db.get.return_value = SimpleNamespace(
        extraction_id=1,
        document_id=100,
    )

    db.scalars.return_value.one_or_none.return_value = (
        make_document()
    )

    with patch.object(
        registration,
        "validate_invoice_extraction",
        return_value=validation_result,
    ):
        with pytest.raises(
            registration.InvoiceRegistrationError,
            match=expected_message,
        ):
            registration.register_invoice_from_extraction(
                db, 1
            )

    db.rollback.assert_called_once()
    db.add.assert_not_called()
    db.commit.assert_not_called()


# ---------------------------------------
# 9. Registration API error responses
# ---------------------------------------

@pytest.mark.parametrize(
    "exception, expected_status",
    [
        (
            registration.InvoiceRegistrationNotFoundError(
                "Invoice extraction record not found."
            ),
            404,
        ),
        (
            registration.InvoiceRegistrationError(
                "Invoice validation failed."
            ),
            409,
        ),
        (
            registration.InvoiceRegistrationError(
                "Duplicate invoice detected."
            ),
            409,
        ),
    ],
)
def test_registration_api_errors(
    client, exception, expected_status
):
    with patch(
        f"{DOCUMENT_API}.register_invoice_from_extraction",
        side_effect=exception,
    ):
        response = client.post(
            f"{BASE_URL}/extractions/1/register"
        )

        assert response.status_code == expected_status
        assert response.json()["detail"] == str(exception)
