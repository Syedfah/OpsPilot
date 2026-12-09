import json
import secrets

import pytest

from fastapi import FastAPI, Depends
from fastapi.testclient import TestClient

from app.security.api_auth import require_reviewer

from app.security.reviewer_auth import (
    ReviewerIdentity,
    hash_token,
)


app = FastAPI()


@app.get("/protected")
def protected_endpoint(
    reviewer: ReviewerIdentity = Depends(require_reviewer),
):

    return {
        "reviewer_id": reviewer.reviewer_id,
        "role": reviewer.role,
    }


client = TestClient(app)


@pytest.fixture
def reviewer_token(monkeypatch):

    token = secrets.token_urlsafe(32)

    registry = {
        "test-reviewer": {
            "role": "finance_manager",
            "token_hash": hash_token(token),
        }
    }

    monkeypatch.setenv(
        "OPSPILOT_REVIEWERS_JSON",
        json.dumps(registry),
    )

    return token


def test_missing_credentials(reviewer_token):

    response = client.get("/protected")

    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


def test_invalid_credentials(reviewer_token):

    response = client.get(
        "/protected",
        headers={
            "Authorization": "Bearer invalid-token"
        },
    )

    assert response.status_code == 401


def test_unsupported_authentication_scheme(reviewer_token):

    response = client.get(
        "/protected",
        headers={
            "Authorization": "Basic invalid-credentials"
        },
    )

    assert response.status_code == 401


def test_valid_reviewer_credentials(reviewer_token):

    response = client.get(
        "/protected",
        headers={
            "Authorization": f"Bearer {reviewer_token}"
        },
    )

    assert response.status_code == 200

    assert response.json() == {
        "reviewer_id": "test-reviewer",
        "role": "finance_manager",
    }


def test_malformed_reviewer_configuration(monkeypatch):

    monkeypatch.setenv(
        "OPSPILOT_REVIEWERS_JSON",
        "invalid-json",
    )

    response = client.get(
        "/protected",
        headers={
            "Authorization": "Bearer test-token"
        },
    )

    assert response.status_code == 401


def test_empty_reviewer_registry(monkeypatch):

    monkeypatch.setenv(
        "OPSPILOT_REVIEWERS_JSON",
        "{}",
    )

    response = client.get(
        "/protected",
        headers={
            "Authorization": "Bearer test-token"
        },
    )

    assert response.status_code == 401


def test_oversized_token(reviewer_token):

    response = client.get(
        "/protected",
        headers={
            "Authorization": "Bearer " + ("a" * 513)
        },
    )

    assert response.status_code == 401
