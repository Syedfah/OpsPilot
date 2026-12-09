from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from langgraph.store.postgres import PostgresStore

from app.persistence.connection import (
    checkpoint_connection_pool,
)


class DepartmentPreferences(BaseModel):

    model_config = ConfigDict(extra="forbid")

    preferred_currency: str = Field(
        default="INR",
        pattern=r"^[A-Z]{3}$",
    )

    report_format: Literal[
        "summary", "detailed"
    ] = "detailed"

    execution_mode: Literal[
        "sequential", "parallel"
    ] = "sequential"


def department_namespace(
    organization_id: str,
    department_id: str,
) -> tuple[str, ...]:

    organization_id = organization_id.strip()
    department_id = department_id.strip()

    if not organization_id or not department_id:

        raise ValueError(
            "Organization and department IDs are required."
        )

    return (
        "opspilot",
        "organizations",
        organization_id,
        "departments",
        department_id,
        "preferences",
    )


def save_department_preferences(
    organization_id: str,
    department_id: str,
    preferences: DepartmentPreferences,
) -> dict:

    namespace = department_namespace(
        organization_id,
        department_id,
    )

    data = preferences.model_dump(mode="json")

    with checkpoint_connection_pool() as pool:

        store = PostgresStore(pool)

        store.put(
            namespace,
            "workflow_preferences",
            data,
        )

    return data


def get_department_preferences(
    organization_id: str,
    department_id: str,
) -> DepartmentPreferences:

    namespace = department_namespace(
        organization_id,
        department_id,
    )

    with checkpoint_connection_pool() as pool:

        store = PostgresStore(pool)

        item = store.get(
            namespace,
            "workflow_preferences",
        )

        if item is None:

            return DepartmentPreferences()

        return DepartmentPreferences.model_validate(
            item.value
        )


def delete_department_preferences(
    organization_id: str,
    department_id: str,
):

    namespace = department_namespace(
        organization_id,
        department_id,
    )

    with checkpoint_connection_pool() as pool:

        store = PostgresStore(pool)

        store.delete(
            namespace,
            "workflow_preferences",
        )
