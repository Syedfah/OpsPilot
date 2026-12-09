from unittest.mock import patch

import pytest

from fastapi.testclient import TestClient

from app.main import app

from app.workflows.supervisor import (
    supervisor,
    run_supervised_workflow,
    build_supervisor_graph,
)

from app.workflows.parallel import execute_parallel_branches
from app.workflows.retry import execute_with_retry


client = TestClient(app)


@pytest.mark.parametrize(
    "state,expected",
    [
        (
            {"status": "pending"},
            "document_intelligence",
        ),
        (
            {"status": "failed"},
            "report",
        ),
        (
            {"status": "needs_review"},
            "report",
        ),
        (
            {
                "status": "processing",
                "completed_steps": ["invoice_extraction"],
            },
            "validation",
        ),
        (
            {
                "status": "processing",
                "execution_mode": "parallel",
                "completed_steps": ["invoice_extraction"],
            },
            "parallel_analysis",
        ),
        (
            {
                "status": "processing",
                "completed_steps": [
                    "invoice_extraction",
                    "invoice_validation",
                ],
            },
            "policy_intelligence",
        ),
        (
            {
                "status": "processing",
                "completed_steps": [
                    "invoice_extraction",
                    "invoice_validation",
                    "policy_analysis",
                ],
            },
            "report",
        ),
    ],
)
def test_supervisor_routing(state, expected):

    assert supervisor(state).goto == expected


@pytest.mark.parametrize(
    "document_id,policy_id,mode",
    [
        (0, 8, "sequential"),
        (-1, 8, "sequential"),
        (9, 0, "sequential"),
        (9, -1, "sequential"),
        (9, 8, "invalid"),
    ],
)
def test_invalid_workflow_inputs(
    document_id, policy_id, mode
):

    with pytest.raises(ValueError):

        run_supervised_workflow(
            document_id,
            policy_id,
            mode,
        )


def test_graph_compilation():

    graph = build_supervisor_graph()

    assert "parallel_analysis" in graph.get_graph().nodes


def test_parallel_success():

    def validation(state):

        return {
            "status": "processing",
            "validation_result": {"status": "valid"},
            "completed_steps": ["invoice_validation"],
        }

    def policy(state):

        return {
            "status": "processing",
            "policy_result": {"status": "answered"},
            "completed_steps": ["policy_analysis"],
        }

    result = execute_parallel_branches(
        {}, validation, policy
    )

    assert result["status"] == "processing"
    assert result["payment_authorized"] is False
    assert len(result["completed_steps"]) == 2


def test_parallel_failure():

    def validation(state):

        raise RuntimeError("Simulated failure")

    def policy(state):

        return {
            "status": "processing",
            "policy_result": {"status": "answered"},
        }

    result = execute_parallel_branches(
        {}, validation, policy
    )

    assert result["status"] == "failed"
    assert result["payment_authorized"] is False
    assert len(result["errors"]) == 1


def test_parallel_review():

    def validation(state):

        return {
            "status": "needs_review",
            "validation_result": {
                "status": "needs_review"
            },
        }

    def policy(state):

        return {
            "status": "processing",
            "policy_result": {"status": "answered"},
        }

    result = execute_parallel_branches(
        {}, validation, policy
    )

    assert result["status"] == "needs_review"
    assert result["payment_authorized"] is False


def test_parallel_state_isolation():

    state = {
        "extracted_data": {
            "invoice_amount": "125000"
        }
    }

    def validation(branch):

        branch["extracted_data"]["invoice_amount"] = "0"

        return {
            "status": "processing",
            "validation_result": {"status": "valid"},
        }

    def policy(branch):

        assert (
            branch["extracted_data"]["invoice_amount"]
            == "125000"
        )

        return {
            "status": "processing",
            "policy_result": {"status": "answered"},
        }

    result = execute_parallel_branches(
        state, validation, policy
    )

    assert result["status"] == "processing"

    assert (
        state["extracted_data"]["invoice_amount"]
        == "125000"
    )


def test_retry_success():

    attempts = []

    def operation():

        attempts.append(1)

        if len(attempts) < 3:
            raise TimeoutError()

        return "success"

    with (
        patch(
            "app.workflows.retry.is_transient_error",
            return_value=True,
        ),
        patch("app.workflows.retry.time.sleep"),
    ):

        assert execute_with_retry(operation) == "success"

    assert len(attempts) == 3


def test_permanent_failure():

    attempts = []

    def operation():

        attempts.append(1)
        raise ValueError()

    with pytest.raises(ValueError):

        execute_with_retry(operation)

    assert len(attempts) == 1


def test_retry_exhaustion():

    attempts = []

    def operation():

        attempts.append(1)
        raise TimeoutError()

    with (
        patch(
            "app.workflows.retry.is_transient_error",
            return_value=True,
        ),
        patch("app.workflows.retry.time.sleep"),
        pytest.raises(TimeoutError),
    ):

        execute_with_retry(operation)

    assert len(attempts) == 3


@pytest.mark.parametrize(
    "payload",
    [
        {"document_id": 0, "policy_document_id": 8},
        {"document_id": 9, "policy_document_id": 0},
        {"document_id": 9},
        {
            "document_id": 9,
            "policy_document_id": 8,
            "execution_mode": "invalid",
        },
    ],
)
def test_api_invalid_request(payload, legacy_auth_headers):

    response = client.post(
        "/api/v1/workflows/invoice/run",
        headers=legacy_auth_headers,
        json=payload,
    )

    assert response.status_code == 422


def test_api_workflow_response(legacy_auth_headers):

    report = {
        "workflow_id": "test-workflow",
        "document_id": 9,
        "execution_mode": "sequential",
        "status": "completed",
        "execution_time_seconds": 2.5,
        "payment_authorized": False,
        "advisory_only": True,
    }

    with patch(
        "app.api.workflows.run_supervised_workflow",
        return_value=report,
    ) as workflow:

        response = client.post(
            "/api/v1/workflows/invoice/run",
            headers=legacy_auth_headers,
            json={
                "document_id": 9,
                "policy_document_id": 8,
            },
        )

    assert response.status_code == 200
    assert response.json()["status"] == "completed"
    assert response.json()["payment_authorized"] is False

    workflow.assert_called_once_with(
        document_id=9,
        policy_document_id=8,
        execution_mode="sequential",
    )


def test_api_internal_failure(legacy_auth_headers):

    with patch(
        "app.api.workflows.run_supervised_workflow",
        side_effect=RuntimeError("Sensitive error"),
    ):

        response = client.post(
            "/api/v1/workflows/invoice/run",
            headers=legacy_auth_headers,
            json={
                "document_id": 9,
                "policy_document_id": 8,
            },
        )

    assert response.status_code == 500
    assert "Sensitive error" not in response.text

def test_subgraph_preserves_unchanged_status():

    from unittest.mock import Mock
    from app.workflows.supervisor import execute_subgraph

    graph = Mock()

    graph.invoke.return_value = {
        "status": "processing",
        "completed_steps": ["invoice_validation"],
        "validation_result": {"status": "valid"},
    }

    result = execute_subgraph(
        graph,
        {
            "status": "processing",
            "completed_steps": ["invoice_extraction"],
        },
    )

    assert result["status"] == "processing"

    assert result["completed_steps"] == [
        "invoice_validation"
    ]


def test_parallel_subgraph_status_propagation():

    from unittest.mock import Mock
    from app.workflows.supervisor import execute_subgraph
    from app.workflows.parallel import execute_parallel_branches

    validation_graph = Mock()
    policy_graph = Mock()

    validation_graph.invoke.return_value = {
        "status": "processing",
        "validation_result": {"status": "valid"},
        "completed_steps": ["invoice_validation"],
    }

    policy_graph.invoke.return_value = {
        "status": "processing",
        "policy_result": {"status": "answered"},
        "completed_steps": ["policy_analysis"],
    }

    result = execute_parallel_branches(
        {"status": "processing"},
        lambda state: execute_subgraph(
            validation_graph, state
        ),
        lambda state: execute_subgraph(
            policy_graph, state
        ),
    )

    assert result["status"] == "processing"
    assert result["payment_authorized"] is False
    assert len(result["completed_steps"]) == 2



@pytest.fixture
def legacy_auth_headers(monkeypatch):

    import json
    import secrets

    from app.security.reviewer_auth import hash_token

    token = secrets.token_urlsafe(32)

    registry = {
        "legacy-test-director": {
            "role": "finance_director",
            "token_hash": hash_token(token),
        }
    }

    monkeypatch.setenv(
        "OPSPILOT_REVIEWERS_JSON",
        json.dumps(registry),
    )

    return {
        "Authorization": f"Bearer {token}"
    }

