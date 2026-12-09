import os
from getpass import getpass

import uvicorn


def main():

    os.environ["DB_USERNAME"] = "opspilot_runtime"

    password = getpass(
        "Enter opspilot_runtime password: "
    )

    if not password:
        raise ValueError("Runtime password is required.")

    os.environ["DB_PASSWORD"] = password
    os.environ["DEBUG"] = "false"

    from sqlalchemy import text
    from app.database.connection import engine

    try:

        with engine.connect() as connection:

            identity = connection.execute(
                text("SELECT current_user")
            ).scalar_one()

            if identity != "opspilot_runtime":
                raise RuntimeError(
                    "Restricted runtime identity required."
                )

        print("DATABASE IDENTITY VERIFIED")
        print("Running as:", identity)
        print("SQL debug logging: Disabled")
        print("Starting OpsPilot runtime server...")

        uvicorn.run(
            "app.main:app",
            host="127.0.0.1",
            port=8000,
            reload=False,
        )

    finally:

        engine.dispose()
        os.environ.pop("DB_PASSWORD", None)


if __name__ == "__main__":
    main()
