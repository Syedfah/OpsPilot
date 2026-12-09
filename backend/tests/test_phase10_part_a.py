import pytest

from fakeredis import FakeRedis
from pydantic import ValidationError

from app.infrastructure.cache_service import CacheService
from app.infrastructure.task_schema import WorkflowTask
from app.infrastructure.task_queue import TaskQueue

from app.infrastructure.redis_connection import (
    check_redis_connection,
)


@pytest.fixture
def redis_client():

    client = FakeRedis(decode_responses=True)

    yield client

    client.close()


@pytest.fixture
def cache(redis_client):

    return CacheService(redis_client)


@pytest.fixture
def queue(redis_client):

    queue = TaskQueue(redis_client)
    queue.initialize()

    return queue


def create_task():

    return WorkflowTask(
        document_id=11,
        policy_document_id=8,
        requested_by="test-director",
    )


def test_redis_connection(redis_client):

    assert check_redis_connection(redis_client)


def test_cache_set_get(cache):

    value = {"status": "completed", "count": 10}

    assert cache.set("report", value)
    assert cache.get("report") == value


def test_cache_missing(cache):

    assert cache.get("missing") is None


def test_cache_delete(cache):

    cache.set("report", {"status": "ready"})

    assert cache.delete("report")
    assert cache.get("report") is None


def test_cache_exists(cache):

    assert not cache.exists("report")

    cache.set("report", True)

    assert cache.exists("report")


def test_cache_ttl(cache):

    cache.set("report", "ready", ttl=60)

    assert 0 < cache.ttl("report") <= 60


def test_cache_invalid_ttl(cache):

    with pytest.raises(ValueError):

        cache.set("report", "ready", ttl=0)


def test_cache_invalid_key(cache):

    with pytest.raises(ValueError):

        cache.get(" ")


def test_cache_namespace(cache, redis_client):

    cache.set("report", "ready")

    assert redis_client.exists(
        "opspilot:cache:report"
    )


def test_task_serialization():

    task = create_task()

    restored = WorkflowTask.model_validate_json(
        task.model_dump_json()
    )

    assert restored == task


def test_task_unique_ids():

    assert create_task().task_id != create_task().task_id


def test_invalid_document_id():

    with pytest.raises(ValidationError):

        WorkflowTask(
            document_id=0,
            policy_document_id=8,
            requested_by="test-director",
        )


def test_invalid_execution_mode():

    with pytest.raises(ValidationError):

        WorkflowTask(
            document_id=11,
            policy_document_id=8,
            execution_mode="invalid",
            requested_by="test-director",
        )


def test_queue_initialization(queue):

    queue.initialize()

    assert queue.pending_count() == 0


def test_queue_enqueue_receive(queue):

    task = create_task()

    message_id = queue.enqueue(task)

    messages = queue.receive("worker-1")

    assert len(messages) == 1

    assert messages[0][0] == message_id
    assert messages[0][1] == task


def test_queue_pending_message(queue):

    queue.enqueue(create_task())

    queue.receive("worker-1")

    assert queue.pending_count() == 1


def test_queue_acknowledgement(queue):

    message_id = queue.enqueue(create_task())

    queue.receive("worker-1")

    assert queue.acknowledge(message_id)

    assert queue.pending_count() == 0


def test_queue_empty(queue):

    assert queue.receive("worker-1") == []


def test_queue_multiple_consumers(queue):

    first = create_task()
    second = create_task()

    queue.enqueue(first)
    queue.enqueue(second)

    result_a = queue.receive("worker-1")
    result_b = queue.receive("worker-2")

    assert result_a[0][1] == first
    assert result_b[0][1] == second

    assert result_a[0][0] != result_b[0][0]


def test_queue_no_duplicate_new_delivery(queue):

    queue.enqueue(create_task())

    assert len(queue.receive("worker-1")) == 1

    assert queue.receive("worker-2") == []
