from redis import Redis
from redis.exceptions import ResponseError

from app.infrastructure.task_schema import WorkflowTask


class TaskQueue:

    STREAM = "opspilot:tasks"
    GROUP = "opspilot-workers"

    def __init__(self, client: Redis):

        self.client = client

    def initialize(self):

        try:

            self.client.xgroup_create(
                name=self.STREAM,
                groupname=self.GROUP,
                id="0",
                mkstream=True,
            )

        except ResponseError as exc:

            if "BUSYGROUP" not in str(exc):
                raise

    def enqueue(self, task: WorkflowTask) -> str:

        return self.client.xadd(
            self.STREAM,
            {
                "payload": task.model_dump_json()
            },
        )

    def receive(
        self,
        consumer: str,
        count: int = 1,
    ) -> list[tuple[str, WorkflowTask]]:

        if not consumer.strip():
            raise ValueError("Consumer name is required.")

        if not 1 <= count <= 100:
            raise ValueError("Invalid message count.")

        messages = self.client.xreadgroup(
            groupname=self.GROUP,
            consumername=consumer,
            streams={self.STREAM: ">"},
            count=count,
        )

        tasks = []

        for stream, entries in messages:

            for message_id, fields in entries:

                task = WorkflowTask.model_validate_json(
                    fields["payload"]
                )

                tasks.append(
                    (message_id, task)
                )

        return tasks

    def acknowledge(self, message_id: str) -> bool:

        return bool(
            self.client.xack(
                self.STREAM,
                self.GROUP,
                message_id,
            )
        )

    def pending_count(self) -> int:

        result = self.client.xpending(
            self.STREAM,
            self.GROUP,
        )

        return result["pending"]


    def reclaim_pending(
        self,
        consumer: str,
        min_idle_ms: int = 300000,
        count: int = 10,
        start_id: str = "0-0",
    ):

        if not consumer.strip():
            raise ValueError("Consumer name is required.")

        if min_idle_ms < 1 or not 1 <= count <= 100:
            raise ValueError("Invalid recovery configuration.")

        response = self.client.xautoclaim(
            name=self.STREAM,
            groupname=self.GROUP,
            consumername=consumer,
            min_idle_time=min_idle_ms,
            start_id=start_id,
            count=count,
        )

        next_id = response[0]
        entries = response[1]

        tasks = []

        for message_id, fields in entries:

            task = WorkflowTask.model_validate_json(
                fields["payload"]
            )

            tasks.append((message_id, task))

        return next_id, tasks
