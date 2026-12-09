from sqlalchemy import text

from app.database.connection import engine


ALLOWED_SUMMARIES = {
    "business": (
        ("vendors", "vendors"),
        ("purchase_orders", "purchase_orders"),
        ("invoices", "invoices"),
    ),
    "workflows": (
        ("approval_requests", "approval_requests"),
        ("background_tasks", "background_tasks"),
    ),
}


def get_database_summary(category: str) -> dict:

    if category not in ALLOWED_SUMMARIES:
        raise ValueError("Unsupported summary category.")

    with engine.connect() as connection:

        with connection.begin():

            connection.execute(
                text("SET TRANSACTION READ ONLY")
            )

            username = connection.execute(
                text("SELECT current_user")
            ).scalar_one()

            if username != "opspilot_runtime":
                raise PermissionError(
                    "Restricted database account required."
                )

            result = {}

            for label, table in ALLOWED_SUMMARIES[category]:

                result[label] = connection.execute(
                    text(f"SELECT COUNT(*) FROM {table}")
                ).scalar_one()

            return result


def get_task_status_summary() -> dict:

    with engine.connect() as connection:

        with connection.begin():

            connection.execute(
                text("SET TRANSACTION READ ONLY")
            )

            username = connection.execute(
                text("SELECT current_user")
            ).scalar_one()

            if username != "opspilot_runtime":
                raise PermissionError(
                    "Restricted database account required."
                )

            rows = connection.execute(
                text(
                    "SELECT status, COUNT(*) "
                    "FROM background_tasks "
                    "GROUP BY status"
                )
            ).all()

            result = {
                "queued": 0,
                "running": 0,
                "completed": 0,
                "failed": 0,
                "needs_reconciliation": 0,
            }

            for status, count in rows:

                if status in result:
                    result[status] = count

            return result
