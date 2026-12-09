import json
import secrets

import pytest

from unittest.mock import patch
from fastapi.testclient import TestClient

from app.main import app
from app.security.reviewer_auth import hash_token


PATH = "/api/v1/workflows/invoice/run"

PAYLOAD = {
    "document_id": 11,
    "policy_document_id": 8,
    "execution_mode": "sequential",
}


@pytest.fixture
def client():

    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def headers(monkeypatch):

    registry = {}
    result = {}

    for role in (
        "finance_director",
        "finance_manager",
        "procurement_manager",
    ):

        token = secrets.token_urlsafe(32)

        registry[f"test-{role}"] = {
            "role": role,
            "token_hash": hash_token(token),
        }

        result[role] = {
            "Authorization": f"Bearer {token}"
        }

    monkeypatch.setenv(
        "OPSPILOT_REVIEWERS_JSON",
        json.dumps(registry),
    )

    return result


def test_legacy_deprecation():

    operation = app.openapi()["paths"][PATH]["post"]

    assert operation["deprecated"] is True

    assert {"ReviewerBearer": []} in operation["security"]


def test_legacy_missing_authentication(client):

    response = client.post(PATH, json=PAYLOAD)

    assert response.status_code == 401


def test_legacy_invalid_token(client, headers):

    response = client.post(
        PATH,
        json=PAYLOAD,
        headers={
            "Authorization": "Bearer invalid-token"
        },
    )

    assert response.status_code == 401


@pytest.mark.parametrize(
    "role",
    ["finance_manager", "procurement_manager"],
)
def test_legacy_unauthorized_role(client, headers, role):

    with patch(
        "app.api.workflows.run_supervised_workflow"
    ) as workflow:

        response = client.post(
            PATH,
            json=PAYLOAD,
            headers=headers[role],
        )

        assert response.status_code == 403

        workflow.assert_not_called()


def test_legacy_authorized_director(client, headers):

    report = {
        "workflow_id": "legacy-test-workflow",
        "document_id": 11,
        "execution_mode": "sequential",
        "status": "completed",
        "execution_time_seconds": 1.0,
        "payment_authorized": False,
        "advisory_only": True,
    }

    with patch(
        "app.api.workflows.run_supervised_workflow",
        return_value=report,
    ) as workflow:

        response = client.post(
            PATH,
            json=PAYLOAD,
            headers=headers["finance_director"],
        )

        assert response.status_code == 200

        result = response.json()

        assert result["payment_authorized"] is False
        assert result["advisory_only"] is True

        workflow.assert_called_once()
