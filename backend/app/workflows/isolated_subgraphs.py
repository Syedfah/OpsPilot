from langgraph.graph import StateGraph, START, END

from app.workflows.branch_state import (
    ValidationBranchState,
    PolicyBranchState,
    ValidationBranchOutput,
    PolicyBranchOutput,
)

from app.workflows.monitoring import monitored_node

from app.agents.validation_agent import validation_agent
from app.agents.policy_agent import policy_agent


def run_validation_branch(state: ValidationBranchState):

    execute = monitored_node(
        "invoice_validation",
        validation_agent,
    )

    result = execute(state)

    return {
        "validation_output": result
    }


def run_policy_branch(state: PolicyBranchState):

    execute = monitored_node(
        "policy_analysis",
        policy_agent,
    )

    result = execute(state)

    return {
        "policy_output": result
    }


def build_isolated_validation_graph():

    builder = StateGraph(
        ValidationBranchState,
        output_schema=ValidationBranchOutput,
    )

    builder.add_node(
        "validate_invoice",
        run_validation_branch,
    )

    builder.add_edge(START, "validate_invoice")
    builder.add_edge("validate_invoice", END)

    return builder.compile()


def build_isolated_policy_graph():

    builder = StateGraph(
        PolicyBranchState,
        output_schema=PolicyBranchOutput,
    )

    builder.add_node(
        "analyze_policy",
        run_policy_branch,
    )

    builder.add_edge(START, "analyze_policy")
    builder.add_edge("analyze_policy", END)

    return builder.compile()
