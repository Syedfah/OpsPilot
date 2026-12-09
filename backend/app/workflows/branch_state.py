from typing import TypedDict


class ValidationBranchState(TypedDict, total=False):

    workflow_id: str
    document_id: int
    extraction_id: int
    validation_output: dict


class PolicyBranchState(TypedDict, total=False):

    workflow_id: str
    document_id: int
    policy_document_id: int
    extracted_data: dict
    policy_output: dict


class ValidationBranchOutput(TypedDict):

    validation_output: dict


class PolicyBranchOutput(TypedDict):

    policy_output: dict
