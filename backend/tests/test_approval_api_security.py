import json
import secrets

from unittest.mock import patch

import pytest

from fastapi.testclient import TestClient

from app.main import app
from app.security.reviewer_auth import hash_token


BASE = "/api/v1/workflows/approval"

START_PAYLOAD = {
    "document_id": 11,
    "policy_document_id": 8,
    "execution_mode": "sequential",
}

REQUESTS = [
    ("POST", f"{BASE}/start", START_PAYLOAD),
    ("GET", f"{BASE}/approval-test", None),
    ("GET", f"{BASE}/approval-test/request", None),
    ("POST", f"{BASE}/approval-test/decision", {
        "decision": "approved",
        "comments": "Test decision",
    }),
    ("POST", f"{BASE}/approval-test/resume", None),
    ("GET", f"{BASE}/approval-test/audit", None),
]


@pytest.fixture
def client():

    with TestClient(app) as test_client:

        yield test_client


@pytest.fixture
def reviewer_headers(monkeypatch):

    registry = {}
    headers = {}

    for role in (
        "procurement_manager",
        "finance_manager",
        "finance_director",
    ):

        token = secrets.token_urlsafe(32)

        registry[f"test-{role}"] = {
            "role": role,
            "token_hash": hash_token(token),
        }

        headers[role] = {
            "Authorization": f"Bearer {token}"
        }

    monkeypatch.setenv(
        "OPSPILOT_REVIEWERS_JSON",
        json.dumps(registry),
    )

    return headers


@pytest.mark.parametrize(
    "method,path,payload",
    REQUESTS,
)
def test_missing_authentication(
    client,
    method,
    path,
    payload,
):

    response = client.request(
        method,
        path,
        json=payload,
    )

    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


@pytest.mark.parametrize(
    "method,path,payload",
    REQUESTS,
)
def test_invalid_authentication(
    client,
    reviewer_headers,
    method,
    path,
    payload,
):

    response = client.request(
        method,
        path,
        json=payload,
        headers={
            "Authorization": "Bearer invalid-token"
        },
    )

    assert response.status_code == 401


@pytest.mark.parametrize(
    "role",
    [
        "procurement_manager",
        "finance_manager",
    ],
)
def test_unauthorized_workflow_initiation(
    client,
    reviewer_headers,
    role,
):

    with patch(
        "app.api.approval_workflows.start_approval_workflow"
    ) as start:

        response = client.post(
            f"{BASE}/start",
            json=START_PAYLOAD,
            headers=reviewer_headers[role],
        )

        assert response.status_code == 403

        start.assert_not_called()


@pytest.mark.parametrize(
    "payload",
    [
        {
            **START_PAYLOAD,
            "document_id": 0,
        },
        {
            **START_PAYLOAD,
            "policy_document_id": -1,
        },
        {
            **START_PAYLOAD,
            "execution_mode": "invalid",
        },
        {
            **START_PAYLOAD,
            "reviewer_role": "finance_director",
        },
    ],
)
def test_invalid_start_payload(
    client,
    reviewer_headers,
    payload,
):

    with patch(
        "app.api.approval_workflows.start_approval_workflow"
    ) as start:

        response = client.post(
            f"{BASE}/start",
            json=payload,
            headers=reviewer_headers["finance_director"],
        )

        assert response.status_code == 422

        start.assert_not_called()


def test_openapi_approval_security():

    schema = app.openapi()

    for method, path, payload in REQUESTS:

        path = path.replace(
            "approval-test",
            "{thread_id}",
        )

        operation = schema["paths"][path][method.lower()]

        assert {"ReviewerBearer": []} in operation["security"]

    security = schema["components"]["securitySchemes"]

    assert security["ReviewerBearer"]["type"] == "http"
    assert security["ReviewerBearer"]["scheme"] == "bearer"
