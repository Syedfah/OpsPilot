import hashlib
import hmac
import json
import os

from dataclasses import dataclass


VALID_REVIEWER_ROLES = {
    "procurement_manager",
    "finance_manager",
    "finance_director",
}


class ReviewerAuthenticationError(Exception):
    pass


@dataclass(frozen=True)
class ReviewerIdentity:

    reviewer_id: str
    role: str


def hash_token(token: str) -> str:

    return hashlib.sha256(
        token.encode("utf-8")
    ).hexdigest()


def load_reviewer_registry() -> dict:

    raw = os.getenv(
        "OPSPILOT_REVIEWERS_JSON",
        "{}",
    )

    try:

        registry = json.loads(raw)

    except json.JSONDecodeError:

        raise ReviewerAuthenticationError(
            "Invalid reviewer configuration."
        ) from None

    if not isinstance(registry, dict):

        raise ReviewerAuthenticationError(
            "Invalid reviewer configuration."
        )

    seen_hashes = set()

    for reviewer_id, details in registry.items():

        if (
            not reviewer_id.strip()
            or len(reviewer_id) > 100
            or not isinstance(details, dict)
        ):

            raise ReviewerAuthenticationError(
                "Invalid reviewer configuration."
            )

        role = details.get("role")
        token_hash = details.get("token_hash")

        if (
            not isinstance(role, str)
            or role not in VALID_REVIEWER_ROLES
        ):

            raise ReviewerAuthenticationError(
                "Invalid configured reviewer role."
            )

        if (
            not isinstance(token_hash, str)
            or len(token_hash) != 64
            or any(
                char not in "0123456789abcdef"
                for char in token_hash
            )
        ):

            raise ReviewerAuthenticationError(
                "Invalid reviewer token hash."
            )

        if token_hash in seen_hashes:

            raise ReviewerAuthenticationError(
                "Duplicate reviewer credentials."
            )

        seen_hashes.add(token_hash)

    return registry


def authenticate_reviewer(
    token: str,
) -> ReviewerIdentity:

    if (
        not isinstance(token, str)
        or not token.strip()
        or len(token) > 512
    ):

        raise ReviewerAuthenticationError(
            "Invalid reviewer credentials."
        )

    registry = load_reviewer_registry()

    supplied_hash = hash_token(token)

    identity = None

    for reviewer_id, details in registry.items():

        if hmac.compare_digest(
            supplied_hash,
            details["token_hash"],
        ):

            identity = ReviewerIdentity(
                reviewer_id=reviewer_id,
                role=details["role"],
            )

    if identity is None:

        raise ReviewerAuthenticationError(
            "Invalid reviewer credentials."
        )

    return identity
