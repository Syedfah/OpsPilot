import hashlib
from contextlib import contextmanager

import psycopg

from app.persistence.connection import (
    get_checkpoint_connection_string,
)

from app.services.approval_service import (
    ApprovalConflictError,
)


def get_workflow_lock_key(thread_id: str) -> int:

    if (
        not isinstance(thread_id, str)
        or not thread_id.strip()
        or len(thread_id) > 100
    ):

        raise ValueError("Invalid workflow identifier.")

    value = f"opspilot:approval:resume:{thread_id}"

    digest = hashlib.sha256(
        value.encode("utf-8")
    ).digest()

    return int.from_bytes(
        digest[:8],
        byteorder="big",
        signed=True,
    )


@contextmanager
def approval_workflow_lock(thread_id: str):

    lock_key = get_workflow_lock_key(thread_id)

    with psycopg.connect(
        get_checkpoint_connection_string(),
        autocommit=True,
        connect_timeout=10,
    ) as connection:

        with connection.cursor() as cursor:

            cursor.execute(
                "SELECT pg_try_advisory_lock(%s)",
                (lock_key,),
            )

            acquired = cursor.fetchone()[0]

        if not acquired:

            raise ApprovalConflictError(
                "Approval workflow is already being resumed."
            )

        try:

            yield

        finally:

            with connection.cursor() as cursor:

                cursor.execute(
                    "SELECT pg_advisory_unlock(%s)",
                    (lock_key,),
                )

                released = cursor.fetchone()[0]

                if not released:

                    raise RuntimeError(
                        "Workflow lock could not be released."
                    )
