from unittest.mock import patch

import pytest

from app.workflows.invoice_graph import (
    build_invoice_graph,
    run_invoice_workflow,
    aggregate_report,
)

from app.workflows.routing import (
    route_after_document,
    route_after_extraction,
    route_after_validation,
)


@pytest.mark.parametrize(
    "router,expected",
    [
        (route_after_document, "extract"),
        (route_after_extraction, "validate"),
        (route_after_validation, "policy"),
    ],
)
def test_successful_routing(router, expected):

    assert router({"status": "processing"}) == expected


@pytest.mark.parametrize(
    "router",
    [
        route_after_document,
        route_after_extraction,
        route_after_validation,
    ],
)
@pytest.mark.parametrize(
    "status",
    ["failed", "needs_review", "pending"],
)
def test_early_exit_routing(router, status):

    assert router({"status": status}) == "report"


@pytest.mark.parametrize(
    "document_id,policy_id",
    [
        (0, 8),
        (-1, 8),
        (1, 0),
        (1, -1),
    ],
)
def test_invalid_workflow_inputs(document_id, policy_id):

    with pytest.raises(ValueError):

        run_invoice_workflow(
            document_id=document_id,
            policy_document_id=policy_id,
        )


def test_successful_report():

    result = aggregate_report({
        "document_id": 10,
        "extraction_id": 20,
        "status": "processing",
        "validation_result": {"status": "valid"},
        "policy_result": {"status": "answered"},
        "completed_steps": ["invoice_validation"],
        "errors": [],
    })

    report = result["final_report"]

    assert report["status"] == "completed"
    assert report["payment_authorized"] is False
    assert report["advisory_only"] is True
    assert report["extraction_id"] == 20


@pytest.mark.parametrize(
    "validation,policy",
    [
        ("needs_review", "answered"),
        ("valid", "insufficient_evidence"),
        ("needs_review", "insufficient_evidence"),
    ],
)
def test_incomplete_report(validation, policy):

    result = aggregate_report({
        "status": "processing",
        "validation_result": {"status": validation},
        "policy_result": {"status": policy},
    })

    assert result["status"] == "needs_review"
    assert result["payment_authorized"] is False


@pytest.mark.parametrize(
    "status",
    ["failed", "needs_review"],
)
def test_report_preserves_failure_status(status):

    result = aggregate_report({
        "status": status,
        "errors": ["Sample error"],
    })

    assert result["status"] == status
    assert result["final_report"]["errors"] == [
        "Sample error"
    ]


def test_payment_authorization_restriction():

    result = aggregate_report({
        "status": "processing",
        "payment_authorized": True,
        "validation_result": {"status": "valid"},
        "policy_result": {"status": "answered"},
    })

    assert result["payment_authorized"] is False
    assert result["final_report"]["payment_authorized"] is False


def document_success(state):

    return {
        "status": "processing",
        "document_text": "Sample invoice",
        "completed_steps": ["document_processing"],
    }


def extraction_success(state):

    return {
        "status": "processing",
        "extraction_id": 20,
        "extracted_data": {
            "invoice_amount": "125000.00",
            "currency": "INR",
        },
        "completed_steps": ["invoice_extraction"],
    }


def validation_success(state):

    return {
        "status": "processing",
        "validation_result": {"status": "valid"},
        "completed_steps": ["invoice_validation"],
    }


def policy_success(state):

    return {
        "status": "processing",
        "policy_result": {"status": "answered"},
        "completed_steps": ["policy_analysis"],
        "payment_authorized": False,
    }


def execute_mock_workflow(failed_stage=None):

    calls = []

    def wrap(name, function):

        def node(state):

            calls.append(name)

            if name == failed_stage:

                return {
                    "status": "failed",
                    "errors": [f"{name} failed"],
                }

            return function(state)

        return node

    with (
        patch(
            "app.workflows.invoice_graph.document_agent",
            wrap("document", document_success),
        ),
        patch(
            "app.workflows.invoice_graph.extraction_agent",
            wrap("extract", extraction_success),
        ),
        patch(
            "app.workflows.invoice_graph.validation_agent",
            wrap("validate", validation_success),
        ),
        patch(
            "app.workflows.invoice_graph.policy_agent",
            wrap("policy", policy_success),
        ),
    ):

        graph = build_invoice_graph()

        result = graph.invoke({
            "document_id": 10,
            "policy_document_id": 8,
            "status": "pending",
            "completed_steps": [],
            "errors": [],
            "payment_authorized": False,
        })

    return result, calls


def test_complete_graph_execution():

    result, calls = execute_mock_workflow()

    assert calls == [
        "document",
        "extract",
        "validate",
        "policy",
    ]

    assert result["status"] == "completed"

    assert result["completed_steps"] == [
        "document_processing",
        "invoice_extraction",
        "invoice_validation",
        "policy_analysis",
        "report_aggregation",
    ]

    assert result["final_report"]["extraction_id"] == 20
    assert result["payment_authorized"] is False


@pytest.mark.parametrize(
    "failed_stage,expected_calls",
    [
        ("document", ["document"]),
        ("extract", ["document", "extract"]),
        (
            "validate",
            ["document", "extract", "validate"],
        ),
        (
            "policy",
            ["document", "extract", "validate", "policy"],
        ),
    ],
)
def test_graph_failure_paths(
    failed_stage,
    expected_calls,
):

    result, calls = execute_mock_workflow(failed_stage)

    assert calls == expected_calls
    assert result["status"] == "failed"
    assert result["final_report"]["errors"] == [
        f"{failed_stage} failed"
    ]
    assert result["payment_authorized"] is False


def test_graph_nodes_registered():

    graph = build_invoice_graph().get_graph()

    assert {
        "document",
        "extract",
        "validate",
        "policy",
        "report",
    }.issubset(graph.nodes)
