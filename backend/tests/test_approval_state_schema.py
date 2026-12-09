import pytest

from langgraph.checkpoint.memory import InMemorySaver

from app.workflows.approval_supervisor import (
    build_approval_supervisor,
)


@pytest.mark.parametrize(
    "node_name",
    [
        "approval_eligibility",
        "approval_request",
        "human_approval",
        "report",
    ],
)
def test_approval_node_state_channels(node_name):

    graph = build_approval_supervisor(
        checkpointer=InMemorySaver(),
    )

    required_fields = {
        "approval_required",
        "approval_status",
        "approval_id",
        "approval_result",
        "approval_policy_hash",
        "approval_policy_document_id",
    }

    channels = set(
        graph.nodes[node_name].channels
    )

    assert required_fields.issubset(channels)
