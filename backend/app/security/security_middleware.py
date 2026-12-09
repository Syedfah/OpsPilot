import os

from redis.exceptions import RedisError
from starlette.concurrency import run_in_threadpool
from app.security.redis_rate_limiter import RedisRateLimiter

import logging
import re
import time

from collections import OrderedDict, deque
from threading import Lock
from uuid import uuid4

from starlette.responses import JSONResponse


logger = logging.getLogger(__name__)

REQUEST_ID_PATTERN = re.compile(
    r"^[a-zA-Z0-9_-]{1,64}$"
)


class LocalRateLimiter:

    def __init__(
        self,
        limit=120,
        window_seconds=60,
        max_clients=10000,
    ):

        if min(limit, window_seconds, max_clients) <= 0:
            raise ValueError("Invalid rate limit configuration.")

        self.limit = limit
        self.window_seconds = window_seconds
        self.max_clients = max_clients
        self.clients = OrderedDict()
        self.lock = Lock()

    def allow(self, client_id):

        now = time.monotonic()

        with self.lock:

            cutoff = now - self.window_seconds

            while self.clients:

                first = next(iter(self.clients))
                entries = self.clients[first]

                if entries and entries[-1] > cutoff:
                    break

                self.clients.popitem(last=False)

            if client_id not in self.clients:

                if len(self.clients) >= self.max_clients:
                    return False

                self.clients[client_id] = deque()

            entries = self.clients[client_id]

            while entries and entries[0] <= cutoff:
                entries.popleft()

            if len(entries) >= self.limit:
                return False

            entries.append(now)

            self.clients.move_to_end(client_id)

            return True


class SecurityMiddleware:

    def __init__(
        self,
        app,
        rate_limit=120,
        window_seconds=60,
    ):

        self.app = app

        limiter_class = (
            RedisRateLimiter
            if os.getenv("OPSPILOT_RATE_LIMIT_BACKEND") == "redis"
            else LocalRateLimiter
        )

        self.limiter = limiter_class(
            limit=rate_limit,
            window_seconds=window_seconds,
        )

    async def __call__(self, scope, receive, send):

        if scope["type"] != "http":

            await self.app(scope, receive, send)
            return

        request_id = uuid4().hex
        started = time.perf_counter()

        scope.setdefault("state", {})
        scope["state"]["request_id"] = request_id

        path = scope.get("path", "")
        method = scope.get("method", "")
        client = scope.get("client")

        client_id = client[0] if client else "unknown"

        async def secure_send(message):

            if message["type"] == "http.response.start":

                headers = dict(
                    message.get("headers", [])
                )

                security_headers = {
                    b"x-request-id": request_id.encode(),
                    b"x-content-type-options": b"nosniff",
                    b"x-frame-options": b"DENY",
                    b"referrer-policy": b"no-referrer",
                    b"permissions-policy": (
                        b"camera=(), microphone=(), "
                        b"geolocation=()"
                    ),
                    b"cache-control": b"no-store",
                }

                # Preserve repeated headers such as Set-Cookie.
                original = [
                    (key, value)
                    for key, value in message.get(
                        "headers", []
                    )
                    if key.lower() not in security_headers
                ]

                message["headers"] = (
                    original + list(security_headers.items())
                )

                elapsed = (
                    time.perf_counter() - started
                ) * 1000

                logger.info(
                    "request_id=%s method=%s status=%s "
                    "duration_ms=%.2f",
                    request_id,
                    method,
                    message["status"],
                    elapsed,
                )

            await send(message)

        if path != "/health":

            try:
                allowed = await run_in_threadpool(
                    self.limiter.allow,
                    client_id,
                )
            except RedisError:
                response = JSONResponse(
                    status_code=503,
                    content={
                        "detail": "Service temporarily unavailable.",
                        "request_id": request_id,
                    },
                    headers={"Retry-After": "5"},
                )
                await response(scope, receive, secure_send)
                return

            if not allowed:

                response = JSONResponse(
                    status_code=429,
                    content={
                        "detail": "Too many requests.",
                        "request_id": request_id,
                    },
                    headers={
                        "Retry-After": str(
                            self.limiter.window_seconds
                        )
                    },
                )

                await response(
                    scope,
                    receive,
                    secure_send,
                )

                return

        await self.app(
            scope,
            receive,
            secure_send,
        )
