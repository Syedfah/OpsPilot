from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

from fastapi.testclient import TestClient

from app.main import app
from app.database.session import get_db
from app.rag.chunking import create_policy_chunks
from app.services.policy_ingestion_service import (
    index_policy_document,
    PolicyDocumentNotFoundError,
    PolicyIngestionError,
)


SAMPLE_TEXT = (
    "[Page 1]\n"
    "Invoices require an approved purchase order.\n"
    "[Page 2]\n"
    "Finance manager approval is mandatory."
)


def make_document(**changes):

    values = {
        "document_id": 999,
        "document_type": "policy",
        "processing_status": "completed",
        "original_filename": "test_policy.pdf",
        "extracted_text": SAMPLE_TEXT,
    }

    values.update(changes)

    return SimpleNamespace(**values)


def make_result(status="indexed"):

    return {
        "document_id": 999,
        "filename": "test_policy.pdf",
        "chunks_indexed": 2,
        "status": status,
    }


def test_page_metadata():

    chunks = create_policy_chunks(
        999,
        "test_policy.pdf",
        SAMPLE_TEXT,
    )

    assert len(chunks) == 2
    assert chunks[0].metadata["page_number"] == 1
    assert chunks[1].metadata["page_number"] == 2
    assert chunks[0].metadata["document_id"] == 999


@pytest.mark.parametrize("content", [
    "",
    "   ",
    "Text without page markers",
    "[Page 1]\n",
])
def test_invalid_chunk_content(content):

    with pytest.raises(ValueError):
        create_policy_chunks(
            999,
            "test_policy.pdf",
            content,
        )


def test_invalid_document_id():

    with pytest.raises(ValueError):
        create_policy_chunks(
            0,
            "test_policy.pdf",
            SAMPLE_TEXT,
        )


def test_missing_document():

    db = Mock()
    db.get.return_value = None

    with pytest.raises(PolicyDocumentNotFoundError):
        index_policy_document(db, 999)


@pytest.mark.parametrize("document_type", [
    "invoice",
    "purchase_order",
    "vendor_document",
])
def test_invalid_document_type(document_type):

    db = Mock()

    db.get.return_value = make_document(
        document_type=document_type
    )

    with pytest.raises(PolicyIngestionError):
        index_policy_document(db, 999)


@pytest.mark.parametrize("status", [
    "uploaded",
    "processing",
    "failed",
])
def test_unprocessed_document(status):

    db = Mock()

    db.get.return_value = make_document(
        processing_status=status
    )

    with pytest.raises(PolicyIngestionError):
        index_policy_document(db, 999)


@pytest.mark.parametrize("content", [
    None,
    "",
    "   ",
])
def test_empty_document_text(content):

    db = Mock()

    db.get.return_value = make_document(
        extracted_text=content
    )

    with pytest.raises(PolicyIngestionError):
        index_policy_document(db, 999)


@pytest.mark.parametrize("status", [
    "indexed",
    "already_indexed",
])
def test_successful_ingestion(status):

    db = Mock()
    db.get.return_value = make_document()

    with patch(
        "app.services.policy_ingestion_service.ingest_policy_document",
        return_value=make_result(status),
    ) as ingest:

        result = index_policy_document(db, 999)

        assert result.status == status
        assert result.chunks_indexed == 2

        db.rollback.assert_called_once()

        ingest.assert_called_once_with(
            document_id=999,
            filename="test_policy.pdf",
            extracted_text=SAMPLE_TEXT,
        )


@pytest.fixture
def api_client():

    db = Mock()

    app.dependency_overrides[get_db] = lambda: db

    try:
        with TestClient(app) as client:
            yield client, db
    finally:
        app.dependency_overrides.pop(get_db, None)


def test_api_missing_document(api_client):

    client, db = api_client
    db.get.return_value = None

    response = client.post(
        "/api/v1/rag/documents/999/index"
    )

    assert response.status_code == 404


def test_api_invalid_document(api_client):

    client, db = api_client

    db.get.return_value = make_document(
        document_type="invoice"
    )

    response = client.post(
        "/api/v1/rag/documents/999/index"
    )

    assert response.status_code == 409


def test_api_success(api_client):

    client, db = api_client
    db.get.return_value = make_document()

    with patch(
        "app.services.policy_ingestion_service.ingest_policy_document",
        return_value=make_result(),
    ):

        response = client.post(
            "/api/v1/rag/documents/999/index"
        )

    assert response.status_code == 200
    assert response.json()["chunks_indexed"] == 2
    assert response.json()["status"] == "indexed"


def test_api_invalid_content(api_client):

    client, db = api_client
    db.get.return_value = make_document()

    with patch(
        "app.services.policy_ingestion_service.ingest_policy_document",
        side_effect=ValueError("Invalid content"),
    ):

        response = client.post(
            "/api/v1/rag/documents/999/index"
        )

    assert response.status_code == 400


def test_api_vector_store_failure(api_client):

    client, db = api_client
    db.get.return_value = make_document()

    with patch(
        "app.services.policy_ingestion_service.ingest_policy_document",
        side_effect=RuntimeError("Storage unavailable"),
    ):

        response = client.post(
            "/api/v1/rag/documents/999/index"
        )

    assert response.status_code == 500
    assert response.json()["detail"] == "Policy indexing failed."
