import pytest

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.database.connection import engine


@pytest.mark.parametrize(
    "operation, statement",
    [
        (
            "UPDATE",
            """
            UPDATE public.approval_audit_events
            SET actor_id = 'unauthorized'
            WHERE FALSE
            """,
        ),
        (
            "DELETE",
            """
            DELETE FROM public.approval_audit_events
            WHERE FALSE
            """,
        ),
        (
            "TRUNCATE",
            """
            TRUNCATE TABLE public.approval_audit_events
            """,
        ),
    ],
)
def test_audit_modification_denied(operation, statement):

    with engine.connect() as connection:

        transaction = connection.begin()

        try:

            connection.execute(
                text("SET LOCAL ROLE opspilot_audit_writer")
            )

            role = connection.execute(
                text("SELECT current_user")
            ).scalar_one()

            assert role == "opspilot_audit_writer"

            with pytest.raises(DBAPIError) as error:

                connection.execute(text(statement))

            assert error.value.orig.sqlstate == "42501"

            print(f"UNAUTHORIZED {operation} BLOCKED: PASS")

        finally:

            transaction.rollback()


def test_audit_read_allowed():

    with engine.connect() as connection:

        transaction = connection.begin()

        try:

            connection.execute(
                text("SET LOCAL ROLE opspilot_audit_writer")
            )

            count = connection.execute(
                text("""
                    SELECT COUNT(*)
                    FROM public.approval_audit_events
                """)
            ).scalar_one()

            assert count >= 0

            print("AUTHORIZED AUDIT READ: PASS")

        finally:

            transaction.rollback()


def test_audit_insert_allowed():

    from uuid import uuid4

    with engine.connect() as connection:

        transaction = connection.begin()

        try:

            workflow_id = f"audit-permission-test-{uuid4()}"

            approval_id = connection.execute(
                text("""
                    INSERT INTO public.approval_requests (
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
                        125000.00,
                        'INR',
                        'pending'
                    )
                    RETURNING approval_id
                """),
                {"workflow_id": workflow_id},
            ).scalar_one()

            connection.execute(
                text("SET LOCAL ROLE opspilot_audit_writer")
            )

            assert connection.execute(
                text("SELECT current_user")
            ).scalar_one() == "opspilot_audit_writer"

            event_id = connection.execute(
                text("""
                    INSERT INTO public.approval_audit_events (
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
                        'permission-test',
                        'system',
                        '{}'::jsonb
                    )
                    RETURNING event_id
                """),
                {
                    "approval_id": approval_id,
                    "workflow_id": workflow_id,
                },
            ).scalar_one()

            assert event_id > 0

            event = connection.execute(
                text("""
                    SELECT event_type, workflow_id
                    FROM public.approval_audit_events
                    WHERE event_id = :event_id
                """),
                {"event_id": event_id},
            ).mappings().one()

            assert event["workflow_id"] == workflow_id
            assert event["event_type"] == "approval_requested"

            print("RESTRICTED AUDIT INSERT: PASS")
            print("AUDIT SEQUENCE ACCESS: PASS")
            print("INSERTED AUDIT READ: PASS")

        finally:

            transaction.rollback()

        print("TEMPORARY TRANSACTION ROLLED BACK")
