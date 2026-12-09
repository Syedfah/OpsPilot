import fakeredis

from unittest.mock import patch
from fastapi import FastAPI
from fastapi.testclient import TestClient
from redis.exceptions import ConnectionError

from app.security.redis_rate_limiter import RedisRateLimiter
from app.security.security_middleware import SecurityMiddleware


def test_request_limit():
    limiter = RedisRateLimiter(
        limit=2,
        client=fakeredis.FakeRedis(),
    )

    assert limiter.allow("client-a")
    assert limiter.allow("client-a")
    assert not limiter.allow("client-a")


def test_distributed_counter():
    server = fakeredis.FakeServer()

    first = RedisRateLimiter(
        limit=2,
        client=fakeredis.FakeRedis(server=server),
    )

    second = RedisRateLimiter(
        limit=2,
        client=fakeredis.FakeRedis(server=server),
    )

    assert first.allow("client-a")
    assert second.allow("client-a")
    assert not first.allow("client-a")


def test_independent_clients():
    limiter = RedisRateLimiter(
        limit=1,
        client=fakeredis.FakeRedis(),
    )

    assert limiter.allow("client-a")
    assert not limiter.allow("client-a")
    assert limiter.allow("client-b")


def test_counter_expiration():
    redis = fakeredis.FakeRedis()

    limiter = RedisRateLimiter(
        window_seconds=60,
        client=redis,
    )

    assert limiter.allow("client-a")

    keys = redis.keys("opspilot:rate-limit:*")

    assert len(keys) == 1
    assert 0 < redis.ttl(keys[0]) <= 60


def test_window_not_extended():
    redis = fakeredis.FakeRedis()
    limiter = RedisRateLimiter(client=redis)

    limiter.allow("client-a")

    key = redis.keys("opspilot:rate-limit:*")[0]
    redis.expire(key, 10)

    limiter.allow("client-a")

    assert 0 < redis.ttl(key) <= 10


def test_redis_middleware():
    redis = fakeredis.FakeRedis()
    app = FastAPI()

    @app.get("/")
    def home():
        return {"status": "ok"}

    app.add_middleware(SecurityMiddleware, rate_limit=1)

    with patch.dict(
        "os.environ",
        {"OPSPILOT_RATE_LIMIT_BACKEND": "redis"},
    ):
        with patch(
            "app.security.redis_rate_limiter.create_redis_client",
            return_value=redis,
        ):
            with TestClient(app) as client:
                assert client.get("/").status_code == 200

                response = client.get("/")

                assert response.status_code == 429
                assert "x-request-id" in response.headers


def test_redis_failure():
    app = FastAPI()
    app.add_middleware(SecurityMiddleware)

    @app.get("/")
    def home():
        return {"status": "ok"}

    @app.get("/health")
    def health():
        return {"status": "healthy"}

    with patch.dict(
        "os.environ",
        {"OPSPILOT_RATE_LIMIT_BACKEND": "redis"},
    ):
        with patch(
            "app.security.redis_rate_limiter.RedisRateLimiter.allow",
            side_effect=ConnectionError("Unavailable"),
        ):
            with TestClient(app) as client:
                response = client.get("/")

                assert response.status_code == 503
                assert "x-request-id" in response.headers
                assert client.get("/health").status_code == 200
