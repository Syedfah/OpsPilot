from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.database.connection import engine


@pytest.mark.parametrize(
    "matching_workflow",
    [True, False],
    ids=["matching-workflow", "mismatched-workflow"],
)
def test_approval_audit_workflow_integrity(
    matching_workflow,
):

    workflow_id = f"integrity-test-{uuid4()}"

    with engine.connect() as connection:

        transaction = connection.begin()

        try:

            approval_id = connection.execute(
                text("""
                    INSERT INTO approval_requests (
                        workflow_id,
                        document_id,
                        extraction_id,
                        required_role,
                        invoice_amount,
                        currency,
                        status
                    )
                    VALUES (
                        :workflow_id,
                        11,
                        8,
                        'finance_manager',
                        125000,
                        'INR',
                        'pending'
                    )
                    RETURNING approval_id
                """),
                {"workflow_id": workflow_id},
            ).scalar_one()

            audit_workflow_id = (
                workflow_id
                if matching_workflow
                else f"incorrect-{uuid4()}"
            )

            statement = text("""
                INSERT INTO approval_audit_events (
                    approval_id,
                    workflow_id,
                    event_type,
                    previous_status,
                    new_status,
                    actor_id,
                    actor_role,
                    details
                )
                VALUES (
                    :approval_id,
                    :workflow_id,
                    'approval_requested',
                    NULL,
                    'pending',
                    'integrity-test',
                    'system',
                    CAST('{}' AS jsonb)
                )
                RETURNING event_id
            """)

            parameters = {
                "approval_id": approval_id,
                "workflow_id": audit_workflow_id,
            }

            if matching_workflow:

                event_id = connection.execute(
                    statement,
                    parameters,
                ).scalar_one()

                assert event_id > 0

            else:

                with pytest.raises(IntegrityError) as error:

                    connection.execute(
                        statement,
                        parameters,
                    )

                assert error.value.orig.sqlstate == "23503"

                assert (
                    error.value.orig.diag.constraint_name
                    == "fk_approval_audit_workflow"
                )

        finally:

            transaction.rollback()
