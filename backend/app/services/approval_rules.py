from decimal import Decimal, InvalidOperation
from typing import Literal


ApprovalRole = Literal[
    "procurement_manager",
    "finance_manager",
    "finance_director",
]


def get_required_approval_role(
    amount: Decimal | str | int,
    currency: str,
) -> ApprovalRole:

    try:

        amount = Decimal(str(amount))

    except (InvalidOperation, ValueError, TypeError):

        raise ValueError("Invalid invoice amount.")

    if not amount.is_finite() or amount <= 0:

        raise ValueError(
            "Invoice amount must be finite and positive."
        )

    if currency != "INR":

        raise ValueError(
            "No configured approval policy for this currency."
        )

    if amount <= Decimal("100000"):

        return "procurement_manager"

    if amount <= Decimal("500000"):

        return "finance_manager"

    return "finance_director"


def can_review_approval(
    reviewer_role: str,
    required_role: str,
) -> bool:

    valid_roles = {
        "procurement_manager",
        "finance_manager",
        "finance_director",
    }

    return (
        reviewer_role in valid_roles
        and required_role in valid_roles
        and reviewer_role == required_role
    )
