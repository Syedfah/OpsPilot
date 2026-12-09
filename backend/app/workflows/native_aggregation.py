def aggregate_native_branches(state: dict) -> dict:

    validation = state.get("validation_output") or {}
    policy = state.get("policy_output") or {}

    validation_result = validation.get(
        "validation_result", {}
    )

    policy_result = policy.get(
        "policy_result", {}
    )

    validation_status = validation.get(
        "status", "failed"
    )

    policy_status = policy.get(
        "status", "failed"
    )

    errors = [
        *validation.get("errors", []),
        *policy.get("errors", []),
    ]

    if not validation or not policy:

        status = "failed"

        errors.append(
            "One or more analysis branches returned no result."
        )

    elif "failed" in {
        validation_status,
        policy_status,
    }:

        status = "failed"

    elif (
        validation_status == "processing"
        and policy_status == "processing"
        and validation_result.get("status") == "valid"
        and policy_result.get("status") == "answered"
        and not errors
    ):

        status = "processing"

    else:

        status = "needs_review"

    return {
        "status": status,
        "current_step": "analysis_aggregation",
        "validation_result": validation_result,
        "policy_result": policy_result,
        "completed_steps": [
            *validation.get("completed_steps", []),
            *policy.get("completed_steps", []),
        ],
        "errors": errors,
        "node_metrics": [
            *validation.get("node_metrics", []),
            *policy.get("node_metrics", []),
        ],
        "payment_authorized": False,
    }
