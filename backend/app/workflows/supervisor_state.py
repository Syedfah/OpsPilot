from typing import Annotated, Literal
from operator import add

from app.workflows.state import InvoiceWorkflowState


class SupervisorState(InvoiceWorkflowState, total=False):

    workflow_id: str

    execution_mode: Literal["sequential", "parallel"]

    node_metrics: Annotated[list[dict], add]

    supervisor_decisions: Annotated[list[str], add]

    execution_time_seconds: float
