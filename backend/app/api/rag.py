import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.schemas.rag import PolicyIngestionResponse
from app.services.policy_ingestion_service import (
    index_policy_document,
    PolicyDocumentNotFoundError,
    PolicyIngestionError,
)


logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/rag",
    tags=["RAG - Company Policies"],
)


@router.post(
    "/documents/{document_id}/index",
    response_model=PolicyIngestionResponse,
)
def index_document(
    document_id: int,
    db: Session = Depends(get_db),
):

    try:
        return index_policy_document(
            db=db,
            document_id=document_id,
        )

    except PolicyDocumentNotFoundError as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc),
        ) from exc

    except PolicyIngestionError as exc:
        raise HTTPException(
            status_code=409,
            detail=str(exc),
        ) from exc

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail="Invalid policy document content.",
        ) from exc

    except Exception as exc:
        logger.exception(
            "Policy indexing failed for document %s",
            document_id,
        )

        raise HTTPException(
            status_code=500,
            detail="Policy indexing failed.",
        ) from exc

from app.rag.retrieval import retrieve_policy_context

from app.schemas.rag import (
    PolicySearchRequest,
    PolicySearchResponse,
    PolicyAnswerResponse,
)

from app.services.policy_answer_service import (
    answer_policy_question,
    PolicyAnswerError,
)


@router.post(
    "/search",
    response_model=PolicySearchResponse,
)
def search_policies(request: PolicySearchRequest):

    try:

        sources = retrieve_policy_context(
            question=request.question,
            top_k=request.top_k,
            document_id=request.document_id,
        )

        return PolicySearchResponse(
            question=request.question,
            total_results=len(sources),
            sources=sources,
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc

    except Exception as exc:
        logger.exception("Policy retrieval failed.")

        raise HTTPException(
            status_code=500,
            detail="Policy retrieval failed.",
        ) from exc


@router.post(
    "/ask",
    response_model=PolicyAnswerResponse,
)
def ask_policy(request: PolicySearchRequest):

    try:

        return answer_policy_question(
            question=request.question,
            top_k=request.top_k,
            document_id=request.document_id,
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc

    except PolicyAnswerError as exc:
        raise HTTPException(
            status_code=502,
            detail=str(exc),
        ) from exc

    except Exception as exc:
        logger.exception("Policy question answering failed.")

        raise HTTPException(
            status_code=500,
            detail="Policy question answering failed.",
        ) from exc

from app.schemas.rag import (
    InvoicePolicyRequest,
    InvoicePolicyResponse,
)

from app.services.invoice_policy_service import (
    recommend_invoice_policy,
    InvoicePolicyNotFoundError,
)


@router.post(
    "/invoices/{invoice_id}/recommendation",
    response_model=InvoicePolicyResponse,
)
def invoice_policy_recommendation(
    invoice_id: int,
    request: InvoicePolicyRequest,
):

    try:

        return recommend_invoice_policy(
            invoice_id=invoice_id,
            document_id=request.document_id,
            top_k=request.top_k,
        )

    except InvoicePolicyNotFoundError as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc),
        ) from exc

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc

    except PolicyAnswerError as exc:
        raise HTTPException(
            status_code=502,
            detail=str(exc),
        ) from exc

    except Exception as exc:
        logger.exception("Invoice policy recommendation failed.")

        raise HTTPException(
            status_code=500,
            detail="Invoice policy recommendation failed.",
        ) from exc
