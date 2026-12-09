from types import SimpleNamespace
from unittest.mock import patch, MagicMock
from decimal import Decimal

import pytest

from langchain_core.documents import Document
from fastapi.testclient import TestClient

from app.main import app
from app.rag.retrieval import retrieve_policy_context
from app.schemas.rag import (
    PolicyAnswerOutput,
    PolicyAnswerResponse,
    PolicySource,
)
from app.services.policy_answer_service import (
    answer_policy_question,
    PolicyAnswerError,
)
from app.services.invoice_policy_service import (
    recommend_invoice_policy,
    InvoicePolicyNotFoundError,
)


RETRIEVAL = "app.rag.retrieval"
ANSWER = "app.services.policy_answer_service"
INVOICE = "app.services.invoice_policy_service"

client = TestClient(app)


def sample_source():

    return {
        "source_id": "S1",
        "document_id": 8,
        "filename": "company_policy.pdf",
        "page_number": 2,
        "chunk_index": 1,
        "content": (
            "Invoices above INR 100000 and up to "
            "INR 500000 require finance manager approval."
        ),
        "distance": 0.4,
        "similarity": 0.6,
    }


def sample_chunk(content_hash="current_hash"):

    source = sample_source()

    return Document(
        page_content=source["content"],
        metadata={
            "document_id": 8,
            "filename": source["filename"],
            "page_number": 2,
            "chunk_index": 1,
            "document_type": "policy",
            "content_hash": content_hash,
        },
    )


# SECTION 1: RETRIEVAL VALIDATION

@pytest.mark.parametrize(
    "question",
    ["", "   ", "\n", "a" * 2001],
)
def test_invalid_question(question):

    with pytest.raises(ValueError):
        retrieve_policy_context(question)


@pytest.mark.parametrize("top_k", [0, -1, 21])
def test_invalid_top_k(top_k):

    with pytest.raises(ValueError):
        retrieve_policy_context("Invoice approval", top_k)


@pytest.mark.parametrize("document_id", [0, -1])
def test_invalid_document_id(document_id):

    with pytest.raises(ValueError):
        retrieve_policy_context(
            "Invoice approval",
            document_id=document_id,
        )


# SECTION 2: POLICY INTEGRITY

def test_current_policy_retrieval():

    with patch(
        RETRIEVAL + ".get_vector_store"
    ) as store, patch(
        RETRIEVAL + ".get_current_policy_hashes",
        return_value={8: "current_hash"},
    ):

        store.return_value.similarity_search_with_score.return_value = [
            (sample_chunk(), 0.4)
        ]

        result = retrieve_policy_context(
            "Invoice approval",
            document_id=8,
        )

        assert len(result) == 1
        assert result[0]["source_id"] == "S1"
        assert result[0]["page_number"] == 2
        assert result[0]["similarity"] == 0.6


def test_stale_policy_rejected():

    with patch(
        RETRIEVAL + ".get_vector_store"
    ) as store, patch(
        RETRIEVAL + ".get_current_policy_hashes",
        return_value={8: "new_hash"},
    ):

        store.return_value.similarity_search_with_score.return_value = [
            (sample_chunk("old_hash"), 0.4)
        ]

        assert retrieve_policy_context("Approval") == []


def test_deleted_policy_rejected():

    with patch(
        RETRIEVAL + ".get_vector_store"
    ) as store, patch(
        RETRIEVAL + ".get_current_policy_hashes",
        return_value={},
    ):

        store.return_value.similarity_search_with_score.return_value = [
            (sample_chunk(), 0.4)
        ]

        assert retrieve_policy_context("Approval") == []


def test_invalid_distance_rejected():

    with patch(
        RETRIEVAL + ".get_vector_store"
    ) as store, patch(
        RETRIEVAL + ".get_current_policy_hashes",
        return_value={8: "current_hash"},
    ):

        store.return_value.similarity_search_with_score.return_value = [
            (sample_chunk(), float("nan"))
        ]

        assert retrieve_policy_context("Approval") == []


def test_retrieval_limit():

    with patch(
        RETRIEVAL + ".get_vector_store"
    ) as store, patch(
        RETRIEVAL + ".get_current_policy_hashes",
        return_value={8: "current_hash"},
    ):

        store.return_value.similarity_search_with_score.return_value = [
            (sample_chunk(), 0.4),
            (sample_chunk(), 0.5),
            (sample_chunk(), 0.6),
        ]

        result = retrieve_policy_context(
            "Approval",
            top_k=1,
        )

        assert len(result) == 1


def test_document_metadata_filter():

    with patch(
        RETRIEVAL + ".get_vector_store"
    ) as store, patch(
        RETRIEVAL + ".get_current_policy_hashes",
        return_value={},
    ):

        search = (
            store.return_value
            .similarity_search_with_score
        )

        search.return_value = []

        retrieve_policy_context(
            "Approval",
            document_id=8,
        )

        assert search.call_args.kwargs["filter"] == {
            "$and": [
                {"document_type": "policy"},
                {"document_id": 8},
            ]
        }


# SECTION 3: LLM AND CITATION VALIDATION

def run_mock_answer(output):

    with patch(
        ANSWER + ".retrieve_policy_context",
        return_value=[sample_source()],
    ), patch(
        ANSWER + ".get_llm"
    ), patch(
        ANSWER + ".POLICY_ANSWER_PROMPT"
    ) as prompt:

        chain = MagicMock()
        prompt.__or__.return_value = chain
        chain.invoke.return_value = output

        return answer_policy_question("Invoice approval")


def test_valid_policy_answer():

    result = run_mock_answer(
        PolicyAnswerOutput(
            answer="Finance manager approval required.",
            status="answered",
            source_ids=["S1"],
        )
    )

    assert result.status == "answered"
    assert len(result.sources) == 1
    assert result.sources[0].page_number == 2


@pytest.mark.parametrize(
    "source_ids",
    [
        [],
        ["S999"],
        ["S1", "S999"],
    ],
)
def test_invalid_citations(source_ids):

    result = run_mock_answer(
        PolicyAnswerOutput(
            answer="Finance manager approval required.",
            status="answered",
            source_ids=source_ids,
        )
    )

    assert result.status == "insufficient_evidence"
    assert result.sources == []


def test_duplicate_citations_removed():

    result = run_mock_answer(
        PolicyAnswerOutput(
            answer="Finance manager approval required.",
            status="answered",
            source_ids=["S1", "S1"],
        )
    )

    assert len(result.sources) == 1


def test_empty_answer_rejected():

    result = run_mock_answer(
        PolicyAnswerOutput(
            answer="   ",
            status="answered",
            source_ids=["S1"],
        )
    )

    assert result.status == "insufficient_evidence"


def test_llm_insufficient_evidence():

    result = run_mock_answer(
        PolicyAnswerOutput(
            answer="Not enough information.",
            status="insufficient_evidence",
            source_ids=[],
        )
    )

    assert result.status == "insufficient_evidence"
    assert result.sources == []


def test_no_evidence_skips_llm():

    with patch(
        ANSWER + ".retrieve_policy_context",
        return_value=[],
    ), patch(
        ANSWER + ".get_llm"
    ) as llm:

        result = answer_policy_question("Approval")

        assert result.status == "insufficient_evidence"
        llm.assert_not_called()


def test_invalid_llm_output():

    with pytest.raises(PolicyAnswerError):
        run_mock_answer({"invalid": "response"})


def test_llm_provider_failure():

    with patch(
        ANSWER + ".retrieve_policy_context",
        return_value=[sample_source()],
    ), patch(
        ANSWER + ".get_llm",
        side_effect=RuntimeError("Provider failure"),
    ):

        with pytest.raises(
            PolicyAnswerError,
            match="Unable to generate a policy answer",
        ):
            answer_policy_question("Approval")


# SECTION 4: INVOICE POLICY RECOMMENDATIONS

def sample_invoice():

    return SimpleNamespace(
        invoice_id=8,
        invoice_number="INV-2026-002",
        invoice_amount=Decimal("125000.00"),
        currency="INR",
        verification_status="pending",
    )


def test_invoice_not_found():

    with patch(INVOICE + ".SessionLocal") as session:

        db = session.return_value.__enter__.return_value
        db.get.return_value = None

        with pytest.raises(InvoicePolicyNotFoundError):
            recommend_invoice_policy(999999)


def test_invoice_policy_recommendation():

    answer = PolicyAnswerResponse(
        question="Approval",
        answer="Finance manager approval required.",
        status="answered",
        sources=[PolicySource(**sample_source())],
    )

    with patch(
        INVOICE + ".SessionLocal"
    ) as session, patch(
        INVOICE + ".answer_policy_question",
        return_value=answer,
    ) as llm:

        db = session.return_value.__enter__.return_value
        db.get.return_value = sample_invoice()

        result = recommend_invoice_policy(
            invoice_id=8,
            document_id=8,
        )

        assert result.invoice_id == 8
        assert result.invoice_amount == "125000.00"
        assert result.payment_authorized is False
        assert result.advisory_only is True
        assert result.verification_status == "pending"
        assert len(result.sources) == 1

        question = llm.call_args.kwargs["question"]

        assert "125000.00" in question
        assert "INR" in question

        db.commit.assert_not_called()


def test_invoice_insufficient_evidence():

    answer = PolicyAnswerResponse(
        question="Approval",
        answer="Insufficient evidence.",
        status="insufficient_evidence",
        sources=[],
    )

    with patch(
        INVOICE + ".SessionLocal"
    ) as session, patch(
        INVOICE + ".answer_policy_question",
        return_value=answer,
    ):

        db = session.return_value.__enter__.return_value
        db.get.return_value = sample_invoice()

        result = recommend_invoice_policy(8)

        assert result.status == "insufficient_evidence"
        assert result.payment_authorized is False
        assert result.sources == []


# SECTION 5: FASTAPI ENDPOINTS

def test_search_api():

    with patch(
        "app.api.rag.retrieve_policy_context",
        return_value=[sample_source()],
    ):

        response = client.post(
            "/api/v1/rag/search",
            json={"question": "Invoice approval"},
        )

        assert response.status_code == 200
        assert response.json()["total_results"] == 1


@pytest.mark.parametrize(
    "payload",
    [
        {"question": ""},
        {"question": "Approval", "top_k": 0},
        {"question": "Approval", "top_k": 21},
        {"question": "Approval", "document_id": -1},
    ],
)
def test_invalid_search_api(payload):

    response = client.post(
        "/api/v1/rag/search",
        json=payload,
    )

    assert response.status_code == 422


def test_ask_api():

    answer = PolicyAnswerResponse(
        question="Approval",
        answer="Finance manager approval required.",
        status="answered",
        sources=[PolicySource(**sample_source())],
    )

    with patch(
        "app.api.rag.answer_policy_question",
        return_value=answer,
    ):

        response = client.post(
            "/api/v1/rag/ask",
            json={"question": "Approval"},
        )

        assert response.status_code == 200
        assert response.json()["status"] == "answered"


def test_ask_api_provider_failure():

    with patch(
        "app.api.rag.answer_policy_question",
        side_effect=PolicyAnswerError("Provider failed."),
    ):

        response = client.post(
            "/api/v1/rag/ask",
            json={"question": "Approval"},
        )

        assert response.status_code == 502


def test_invoice_api_not_found():

    with patch(
        "app.api.rag.recommend_invoice_policy",
        side_effect=InvoicePolicyNotFoundError(
            "Invoice not found."
        ),
    ):

        response = client.post(
            "/api/v1/rag/invoices/999999/recommendation",
            json={},
        )

        assert response.status_code == 404
