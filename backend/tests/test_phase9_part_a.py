from uuid import uuid4
from unittest.mock import patch

import pytest

from pydantic import ValidationError

from app.services.memory_service import (
    DepartmentPreferences,
    department_namespace,
    save_department_preferences,
    get_department_preferences,
    delete_department_preferences,
)

from app.services.native_workflow_service import (
    native_workflow_config,
    start_native_workflow,
    get_native_workflow_state,
)

from app.persistence.native_runtime import (
    persistent_native_supervisor,
)

from app.workflows.native_supervisor import (
    build_native_supervisor,
    native_supervisor,
)

from app.workflows.native_aggregation import (
    aggregate_native_branches,
)

from app.workflows.isolated_subgraphs import (
    build_isolated_validation_graph,
    build_isolated_policy_graph,
)


def test_default_preferences():

    preferences = DepartmentPreferences()

    assert preferences.execution_mode == "sequential"
    assert preferences.preferred_currency == "INR"
    assert preferences.report_format == "detailed"


@pytest.mark.parametrize(
    "data",
    [
        {"preferred_currency": "invalid"},
        {"execution_mode": "unknown"},
        {"report_format": "unknown"},
        {"payment_authorized": True},
        {"approval_role": "administrator"},
    ],
)
def test_invalid_preferences(data):

    with pytest.raises(ValidationError):

        DepartmentPreferences(**data)


def test_department_namespace_isolation():

    assert department_namespace(
        "org-a", "finance"
    ) != department_namespace(
        "org-a", "procurement"
    )


def test_organization_namespace_isolation():

    assert department_namespace(
        "org-a", "finance"
    ) != department_namespace(
        "org-b", "finance"
    )


@pytest.mark.parametrize(
    "organization,department",
    [
        ("", "finance"),
        ("org-a", ""),
        (" ", "finance"),
        ("org-a", " "),
    ],
)
def test_invalid_namespace(
    organization,
    department,
):

    with pytest.raises(ValueError):

        department_namespace(
            organization,
            department,
        )


def test_thread_config():

    config = native_workflow_config("thread-123")

    assert config["configurable"]["thread_id"] == (
        "thread-123"
    )


@pytest.mark.parametrize(
    "thread_id",
    ["", " "],
)
def test_invalid_thread_id(thread_id):

    with pytest.raises(ValueError):

        native_workflow_config(thread_id)


@pytest.mark.parametrize(
    "document_id,policy_id,mode",
    [
        (0, 8, "sequential"),
        (-1, 8, "sequential"),
        (11, 0, "sequential"),
        (11, -1, "sequential"),
        (11, 8, "invalid"),
    ],
)
def test_invalid_workflow_input(
    document_id,
    policy_id,
    mode,
):

    with pytest.raises(ValueError):

        start_native_workflow(
            document_id,
            policy_id,
            mode,
        )


def test_native_graph_compiles():

    graph = build_native_supervisor()

    nodes = graph.get_graph().nodes

    assert "supervisor" in nodes
    assert "parallel_analysis" in nodes
    assert "document_intelligence" in nodes
    assert "report" in nodes


@pytest.mark.parametrize(
    "state,target",
    [
        (
            {"status": "pending"},
            "document_intelligence",
        ),
        (
            {"status": "failed"},
            "report",
        ),
        (
            {"status": "needs_review"},
            "report",
        ),
        (
            {
                "status": "processing",
                "completed_steps": ["invoice_extraction"],
                "execution_mode": "sequential",
            },
            "validation",
        ),
        (
            {
                "status": "processing",
                "completed_steps": ["invoice_extraction"],
                "execution_mode": "parallel",
            },
            "parallel_analysis",
        ),
        (
            {
                "status": "processing",
                "completed_steps": [
                    "invoice_extraction",
                    "invoice_validation",
                ],
            },
            "policy_intelligence",
        ),
    ],
)
def test_native_routing(state, target):

    command = native_supervisor(state)

    assert command.goto == target


def test_missing_parallel_output():

    result = aggregate_native_branches({})

    assert result["status"] == "failed"
    assert result["payment_authorized"] is False


def test_validation_output_isolation():

    with patch(
        "app.workflows.isolated_subgraphs.validation_agent",
        return_value={
            "status": "processing",
            "validation_result": {"status": "valid"},
        },
    ):

        result = build_isolated_validation_graph().invoke({
            "workflow_id": "test",
            "document_id": 11,
            "extraction_id": 8,
        })

    assert set(result) == {"validation_output"}


def test_policy_output_isolation():

    with patch(
        "app.workflows.isolated_subgraphs.policy_agent",
        return_value={
            "status": "processing",
            "policy_result": {"status": "answered"},
        },
    ):

        result = build_isolated_policy_graph().invoke({
            "workflow_id": "test",
            "document_id": 11,
            "policy_document_id": 8,
            "extracted_data": {},
        })

    assert set(result) == {"policy_output"}


def test_business_memory_persistence():

    organization = f"pytest-{uuid4()}"

    preferences = DepartmentPreferences(
        execution_mode="parallel",
        report_format="summary",
    )

    try:

        save_department_preferences(
            organization,
            "finance",
            preferences,
        )

        assert get_department_preferences(
            organization,
            "finance",
        ) == preferences

        assert get_department_preferences(
            organization,
            "procurement",
        ) == DepartmentPreferences()

    finally:

        delete_department_preferences(
            organization,
            "finance",
        )


def test_native_workflow_persistence():

    result = start_native_workflow(
        document_id=999999,
        policy_document_id=8,
        execution_mode="sequential",
    )

    thread_id = result["thread_id"]

    try:

        recovered = get_native_workflow_state(
            thread_id
        )

        assert result["status"] == "failed"
        assert recovered["status"] == "failed"

        assert recovered["errors"] == [
            "Document not found."
        ]

        assert recovered["payment_authorized"] is False

        assert recovered["next_nodes"] == []

    finally:

        with persistent_native_supervisor() as (
            graph,
            saver,
            store,
        ):

            saver.delete_thread(thread_id)


def test_unknown_thread():

    with pytest.raises(LookupError):

        get_native_workflow_state(
            str(uuid4())
        )


def test_memory_execution_mode_integration():

    organization = f"pytest-{uuid4()}"
    thread_id = None

    try:

        save_department_preferences(
            organization,
            "finance",
            DepartmentPreferences(
                execution_mode="parallel"
            ),
        )

        result = start_native_workflow(
            document_id=999999,
            policy_document_id=8,
            organization_id=organization,
            department_id="finance",
        )

        thread_id = result["thread_id"]

        assert result["execution_mode"] == "parallel"
        assert result["status"] == "failed"
        assert result["payment_authorized"] is False

    finally:

        if thread_id:

            with persistent_native_supervisor() as (
                graph,
                saver,
                store,
            ):

                saver.delete_thread(thread_id)

        delete_department_preferences(
            organization,
            "finance",
        )
