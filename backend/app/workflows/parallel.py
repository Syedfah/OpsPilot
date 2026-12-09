from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy

from app.workflows.supervisor_state import SupervisorState


def execute_parallel_branches(
    state: SupervisorState,
    validation_function,
    policy_function,
) -> dict:

    def execute_branch(name, function):

        try:

            branch_state = {
                **deepcopy(state),
                "completed_steps": [],
                "errors": [],
                "node_metrics": [],
                "supervisor_decisions": [],
            }

            return function(branch_state)

        except Exception:

            return {
                "status": "failed",
                "errors": [f"{name} branch failed."],
            }

    with ThreadPoolExecutor(max_workers=2) as executor:

        validation_future = executor.submit(
            execute_branch,
            "validation",
            validation_function,
        )

        policy_future = executor.submit(
            execute_branch,
            "policy",
            policy_function,
        )

        validation = validation_future.result()
        policy = policy_future.result()

    statuses = {
        validation.get("status"),
        policy.get("status"),
    }

    validation_result = validation.get(
        "validation_result", {}
    )

    policy_result = policy.get(
        "policy_result", {}
    )

    if "failed" in statuses:

        status = "failed"

    elif (
        validation_result.get("status") == "valid"
        and policy_result.get("status") == "answered"
        and statuses == {"processing"}
    ):

        status = "processing"

    else:

        status = "needs_review"

    return {
        "validation_result": validation_result,
        "policy_result": policy_result,
        "status": status,
        "current_step": "parallel_analysis",
        "completed_steps": (
            validation.get("completed_steps", [])
            + policy.get("completed_steps", [])
        ),
        "errors": (
            validation.get("errors", [])
            + policy.get("errors", [])
        ),
        "node_metrics": (
            validation.get("node_metrics", [])
            + policy.get("node_metrics", [])
        ),
        "payment_authorized": False,
    }

