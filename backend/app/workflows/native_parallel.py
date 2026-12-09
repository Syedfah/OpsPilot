from typing import TypedDict

from langgraph.graph import StateGraph, START, END

from app.workflows.isolated_subgraphs import (
    build_isolated_validation_graph,
    build_isolated_policy_graph,
)

from app.workflows.native_aggregation import (
    aggregate_native_branches,
)


class ParallelAnalysisState(TypedDict, total=False):

    workflow_id: str
    document_id: int
    extraction_id: int
    policy_document_id: int
    extracted_data: dict

    validation_output: dict
    policy_output: dict
    analysis_output: dict


class ParallelAnalysisOutput(TypedDict):

    analysis_output: dict


def aggregate_results(state: ParallelAnalysisState):

    return {
        "analysis_output": aggregate_native_branches(
            state
        )
    }


def build_native_parallel_graph(
    restrict_output=False,
):

    options = {}

    if restrict_output:

        options["output_schema"] = (
            ParallelAnalysisOutput
        )

    builder = StateGraph(
        ParallelAnalysisState,
        **options,
    )

    builder.add_node(
        "validation",
        build_isolated_validation_graph(),
    )

    builder.add_node(
        "policy",
        build_isolated_policy_graph(),
    )

    builder.add_node(
        "aggregate",
        aggregate_results,
    )

    builder.add_edge(START, "validation")
    builder.add_edge(START, "policy")

    builder.add_edge(
        ["validation", "policy"],
        "aggregate",
    )

    builder.add_edge("aggregate", END)

    return builder.compile()
