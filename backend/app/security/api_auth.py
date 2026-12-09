from fastapi import Depends, HTTPException, status

from fastapi.security import (
    HTTPBearer,
    HTTPAuthorizationCredentials,
)

from app.security.reviewer_auth import (
    ReviewerIdentity,
    ReviewerAuthenticationError,
    authenticate_reviewer,
)


reviewer_bearer = HTTPBearer(
    auto_error=False,
    scheme_name="ReviewerBearer",
    description="OpsPilot reviewer access token",
)


def require_reviewer(
    credentials: HTTPAuthorizationCredentials | None = Depends(
        reviewer_bearer
    ),
) -> ReviewerIdentity:

    if (
        credentials is None
        or credentials.scheme.lower() != "bearer"
    ):

        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Reviewer authentication required.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:

        return authenticate_reviewer(
            credentials.credentials
        )

    except ReviewerAuthenticationError:

        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid reviewer credentials.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from None
