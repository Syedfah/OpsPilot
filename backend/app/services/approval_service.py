from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models.approval import ApprovalRequest
from app.models.document import Document
from app.models.invoice_extraction import (
    InvoiceExtractionRecord,
)

from app.schemas.approval import (
    ApprovalDecision,
    ApprovalResponse,
)

from app.services.approval_rules import (
    get_required_approval_role,
    can_review_approval,
)


from app.services.approval_audit_service import (
    record_approval_audit_event,
)


class ApprovalConflictError(Exception):
    pass


class ApprovalPermissionError(Exception):
    pass


def create_approval_request(
    db: Session,
    workflow_id: str,
    document_id: int,
    extraction_id: int,
) -> ApprovalResponse:

    if not workflow_id.strip() or len(workflow_id) > 100:

        raise ValueError("Invalid workflow ID.")

    try:

        document = db.get(Document, document_id)

        if document is None:

            raise LookupError("Document not found.")

        if document.document_type != "invoice":

            raise ValueError("Only invoices require approval.")

        if document.processing_status != "completed":

            raise ValueError("Document processing incomplete.")

        extraction = db.get(
            InvoiceExtractionRecord,
            extraction_id,
        )

        if extraction is None:

            raise LookupError("Extraction not found.")

        if extraction.document_id != document_id:

            raise ValueError(
                "Extraction does not belong to this document."
            )

        data = extraction.extracted_data or {}

        try:

            amount = Decimal(
                str(data.get("invoice_amount"))
            )

        except (InvalidOperation, ValueError, TypeError):

            raise ValueError("Invalid extracted amount.")

        currency = data.get("currency")

        role = get_required_approval_role(
            amount,
            currency,
        )

        if amount > Decimal("9999999999.99"):

            raise ValueError("Amount exceeds supported range.")

        if amount != amount.quantize(Decimal("0.01")):

            raise ValueError(
                "Amount cannot exceed two decimal places."
            )

        statement = insert(ApprovalRequest).values(
            workflow_id=workflow_id,
            document_id=document_id,
            extraction_id=extraction_id,
            required_role=role,
            invoice_amount=amount,
            currency=currency,
            status="pending",
        ).on_conflict_do_nothing(
            index_elements=["workflow_id"]
        )

        inserted_id = db.execute(
            statement.returning(
                ApprovalRequest.approval_id
            )
        ).scalar_one_or_none()

        approval = db.execute(
            select(ApprovalRequest).where(
                ApprovalRequest.workflow_id == workflow_id
            )
        ).scalar_one()

        if (
            approval.document_id != document_id
            or approval.extraction_id != extraction_id
            or approval.invoice_amount != amount
            or approval.currency != currency
            or approval.required_role != role
        ):

            raise ApprovalConflictError(
                "Workflow already has a different approval request."
            )

        if inserted_id is not None:

            record_approval_audit_event(
                db=db,
                approval=approval,
                event_type="approval_requested",
                previous_status=None,
                actor_id="opspilot-system",
                actor_role="system",
                details={
                    "document_id": document_id,
                    "extraction_id": extraction_id,
                    "invoice_amount": str(amount),
                    "currency": currency,
                    "required_role": role,
                },
            )

        response = ApprovalResponse.model_validate(
            approval
        )

        db.commit()

        return response

    except Exception:

        db.rollback()

        raise


def get_approval_request(
    db: Session,
    workflow_id: str,
) -> ApprovalResponse:

    approval = db.execute(
        select(ApprovalRequest).where(
            ApprovalRequest.workflow_id == workflow_id
        )
    ).scalar_one_or_none()

    if approval is None:

        raise LookupError("Approval request not found.")

    return ApprovalResponse.model_validate(approval)


def record_approval_decision(
    db: Session,
    workflow_id: str,
    reviewer_id: str,
    reviewer_role: str,
    decision: ApprovalDecision,
) -> ApprovalResponse:

    if not reviewer_id.strip() or len(reviewer_id) > 100:

        raise ValueError("Invalid reviewer identity.")

    comments = decision.comments.strip()

    if not comments:

        raise ValueError("Reviewer comments are required.")

    try:

        approval = db.execute(
            select(ApprovalRequest).where(
                ApprovalRequest.workflow_id == workflow_id
            ).with_for_update().execution_options(
                populate_existing=True
            )
        ).scalar_one_or_none()

        if approval is None:

            raise LookupError("Approval request not found.")

        if not can_review_approval(
            reviewer_role,
            approval.required_role,
        ):

            raise ApprovalPermissionError(
                "Reviewer does not have the required role."
            )

        if approval.status != "pending":

            raise ApprovalConflictError(
                "Approval decision has already been recorded."
            )

        if decision.decision == "approved":
            from sqlalchemy import text

            db.execute(
                text("SELECT pg_advisory_xact_lock(:key)"),
                {"key": -7000000000000000000 + approval.document_id},
            )

            existing_approved = db.scalar(
                select(ApprovalRequest.approval_id)
                .where(
                    ApprovalRequest.document_id == approval.document_id,
                    ApprovalRequest.approval_id != approval.approval_id,
                    ApprovalRequest.status == "approved",
                )
                .limit(1)
            )

            if existing_approved is not None:
                raise ApprovalConflictError(
                    "Another approval for this document is already approved."
                )

        approval.status = decision.decision
        approval.reviewer_id = reviewer_id
        approval.reviewer_role = reviewer_role
        approval.comments = comments

        approval.decided_at = datetime.now(
            timezone.utc
        )

        db.flush()

        record_approval_audit_event(
            db=db,
            approval=approval,
            event_type=f"approval_{decision.decision}",
            previous_status="pending",
            actor_id=reviewer_id,
            actor_role=reviewer_role,
            details={
                "comments": comments,
                "invoice_amount": str(
                    approval.invoice_amount
                ),
                "currency": approval.currency,
                "payment_authorized": False,
            },
        )

        response = ApprovalResponse.model_validate(
            approval
        )

        db.commit()

        return response

    except Exception:

        db.rollback()

        raise
