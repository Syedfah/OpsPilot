import hashlib

from app.infrastructure.redis_connection import create_redis_client


class RedisRateLimiter:

    def __init__(
        self,
        limit=120,
        window_seconds=60,
        client=None,
        prefix="opspilot:rate-limit:",
    ):
        if min(limit, window_seconds) <= 0:
            raise ValueError("Invalid rate limit configuration.")

        self.limit = limit
        self.window_seconds = window_seconds
        self.client = (
            client if client is not None
            else create_redis_client()
        )
        self.prefix = prefix

    def allow(self, client_id):

        digest = hashlib.sha256(
            client_id.encode("utf-8")
        ).hexdigest()

        key = self.prefix + digest

        with self.client.pipeline(transaction=True) as pipe:
            pipe.incr(key)
            pipe.expire(
                key,
                self.window_seconds,
                nx=True,
            )
            count, _ = pipe.execute()

        return count <= self.limit
