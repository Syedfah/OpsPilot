import logging

from fastapi import APIRouter, HTTPException, Depends

from app.security.approval_api_access import (
    require_workflow_starter,
)

from app.schemas.workflow import (
    WorkflowRequest,
    WorkflowResponse,
)

from app.workflows.supervisor import (
    run_supervised_workflow,
)


logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/workflows",
    tags=["AI Workflow Intelligence"],
)


@router.post(
    "/invoice/run",
    response_model=WorkflowResponse,
    deprecated=True,
    summary="Legacy advisory invoice analysis",
    description=(
        "Advisory analysis only. Does not provide human approval "
        "or payment authorization. Use the persistent approval "
        "workflow endpoints for human-reviewed processing."
    ),
    dependencies=[Depends(require_workflow_starter)],
)
def execute_invoice_workflow(
    request: WorkflowRequest,
):

    try:

        result = run_supervised_workflow(
            document_id=request.document_id,
            policy_document_id=request.policy_document_id,
            execution_mode=request.execution_mode,
        )

        return WorkflowResponse.model_validate(result)

    except Exception:

        logger.exception("Invoice workflow execution failed.")

        raise HTTPException(
            status_code=500,
            detail="Unable to execute invoice workflow.",
        )
