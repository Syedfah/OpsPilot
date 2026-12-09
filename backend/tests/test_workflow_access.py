from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

from app.security.reviewer_auth import ReviewerIdentity

from app.security.workflow_access import (
    authorize_workflow_access,
)

from app.services.approval_service import (
    ApprovalPermissionError,
)


ROLES = [
    "procurement_manager",
    "finance_manager",
    "finance_director",
]


@pytest.mark.parametrize("reviewer_role", ROLES)
@pytest.mark.parametrize("required_role", ROLES)
def test_workflow_role_authorization(
    reviewer_role,
    required_role,
):

    db = Mock()

    reviewer = ReviewerIdentity(
        reviewer_id="test-reviewer",
        role=reviewer_role,
    )

    approval = SimpleNamespace(
        workflow_id="approval-test-123",
        required_role=required_role,
        status="pending",
    )

    with patch(
        "app.security.workflow_access.get_approval_request",
        return_value=approval,
    ):

        if reviewer_role == required_role:

            result = authorize_workflow_access(
                db,
                approval.workflow_id,
                reviewer,
            )

            assert result is approval

        else:

            with pytest.raises(ApprovalPermissionError):

                authorize_workflow_access(
                    db,
                    approval.workflow_id,
                    reviewer,
                )


@pytest.mark.parametrize(
    "workflow_id",
    [
        "",
        "invalid-workflow",
        "native-test-123",
        "approval-" + ("a" * 100),
        None,
    ],
)
def test_invalid_workflow_id(workflow_id):

    reviewer = ReviewerIdentity(
        reviewer_id="test-reviewer",
        role="finance_manager",
    )

    with patch(
        "app.security.workflow_access.get_approval_request"
    ) as lookup:

        with pytest.raises(LookupError):

            authorize_workflow_access(
                Mock(),
                workflow_id,
                reviewer,
            )

        lookup.assert_not_called()


def test_unknown_workflow():

    reviewer = ReviewerIdentity(
        reviewer_id="test-reviewer",
        role="finance_manager",
    )

    with patch(
        "app.security.workflow_access.get_approval_request",
        side_effect=LookupError("Workflow not found."),
    ):

        with pytest.raises(LookupError):

            authorize_workflow_access(
                Mock(),
                "approval-unknown",
                reviewer,
            )


@pytest.mark.parametrize(
    "approval_status",
    ["pending", "approved", "rejected"],
)
def test_authorized_workflow_status_access(
    approval_status,
):

    reviewer = ReviewerIdentity(
        reviewer_id="test-reviewer",
        role="finance_manager",
    )

    approval = SimpleNamespace(
        workflow_id="approval-test-123",
        required_role="finance_manager",
        status=approval_status,
    )

    with patch(
        "app.security.workflow_access.get_approval_request",
        return_value=approval,
    ):

        result = authorize_workflow_access(
            Mock(),
            approval.workflow_id,
            reviewer,
        )

        assert result.status == approval_status
