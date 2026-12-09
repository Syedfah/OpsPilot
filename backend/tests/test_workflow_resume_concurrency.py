from concurrent.futures import ThreadPoolExecutor
from threading import Event
from uuid import uuid4
from unittest.mock import patch

import pytest

from app.services.approval_service import (
    ApprovalConflictError,
)

from app.services.approval_workflow_service import (
    resume_approval_workflow,
)


TARGET = (
    "app.services.approval_workflow_service."
    "_resume_approval_workflow"
)


def new_workflow_id():

    return f"approval-test-{uuid4()}"


def test_concurrent_resume_is_blocked():

    workflow_id = new_workflow_id()

    entered = Event()
    release = Event()

    expected = {
        "thread_id": workflow_id,
        "status": "completed",
        "payment_authorized": False,
    }

    def execute(thread_id):

        entered.set()

        if not release.wait(timeout=15):

            raise TimeoutError("Test execution timed out.")

        return expected

    with patch(TARGET, side_effect=execute) as mocked:

        with ThreadPoolExecutor(max_workers=2) as executor:

            first = executor.submit(
                resume_approval_workflow,
                workflow_id,
            )

            try:

                assert entered.wait(timeout=10)

                second = executor.submit(
                    resume_approval_workflow,
                    workflow_id,
                )

                with pytest.raises(ApprovalConflictError):

                    second.result(timeout=10)

                assert mocked.call_count == 1

            finally:

                release.set()

            assert first.result(timeout=10) == expected


def test_independent_workflows_can_resume():

    workflow_a = new_workflow_id()
    workflow_b = new_workflow_id()

    entered = Event()
    release = Event()

    def execute(thread_id):

        if thread_id == workflow_a:

            entered.set()

            if not release.wait(timeout=15):

                raise TimeoutError("Test execution timed out.")

        return {
            "thread_id": thread_id,
            "status": "completed",
            "payment_authorized": False,
        }

    with patch(TARGET, side_effect=execute):

        with ThreadPoolExecutor(max_workers=2) as executor:

            first = executor.submit(
                resume_approval_workflow,
                workflow_a,
            )

            try:

                assert entered.wait(timeout=10)

                second = executor.submit(
                    resume_approval_workflow,
                    workflow_b,
                )

                result = second.result(timeout=10)

                assert result["thread_id"] == workflow_b
                assert result["status"] == "completed"
                assert not first.done()

            finally:

                release.set()

            assert first.result(timeout=10)["thread_id"] == workflow_a


def test_resume_lock_released_after_exception():

    workflow_id = new_workflow_id()

    with patch(
        TARGET,
        side_effect=RuntimeError("Simulated execution failure."),
    ):

        with pytest.raises(
            RuntimeError,
            match="Simulated execution failure.",
        ):

            resume_approval_workflow(workflow_id)

    expected = {
        "thread_id": workflow_id,
        "status": "completed",
        "payment_authorized": False,
    }

    with patch(TARGET, return_value=expected) as mocked:

        result = resume_approval_workflow(workflow_id)

        assert result == expected

        mocked.assert_called_once_with(workflow_id)


def test_sequential_resume_requests_are_allowed():

    workflow_id = new_workflow_id()

    expected = {
        "thread_id": workflow_id,
        "status": "completed",
        "payment_authorized": False,
    }

    with patch(TARGET, return_value=expected) as mocked:

        first = resume_approval_workflow(workflow_id)
        second = resume_approval_workflow(workflow_id)

        assert first == second == expected
        assert mocked.call_count == 2
