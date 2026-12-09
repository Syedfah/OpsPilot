import os

from redis import Redis


def create_redis_client() -> Redis:

    return Redis.from_url(
        os.getenv(
            "OPSPILOT_REDIS_URL",
            "redis://127.0.0.1:6379/0",
        ),
        decode_responses=True,
        socket_connect_timeout=3,
        socket_timeout=5,
        health_check_interval=30,
    )


def check_redis_connection(client: Redis) -> bool:

    return bool(client.ping())
