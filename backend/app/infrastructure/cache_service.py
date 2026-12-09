import json

from redis import Redis


class CacheService:

    def __init__(self, client: Redis):

        self.client = client
        self.prefix = "opspilot:cache:"

    def _key(self, key: str) -> str:

        if not isinstance(key, str) or not key.strip():
            raise ValueError("Cache key is required.")

        return f"{self.prefix}{key}"

    def set(
        self,
        key: str,
        value,
        ttl: int = 300,
    ) -> bool:

        if type(ttl) is not int or ttl <= 0:
            raise ValueError("TTL must be a positive integer.")

        payload = json.dumps(
            value,
            allow_nan=False,
        )

        return bool(
            self.client.set(
                self._key(key),
                payload,
                ex=ttl,
            )
        )

    def get(self, key: str):

        value = self.client.get(self._key(key))

        if value is None:
            return None

        return json.loads(value)

    def delete(self, key: str) -> bool:

        return bool(
            self.client.delete(self._key(key))
        )

    def exists(self, key: str) -> bool:

        return bool(
            self.client.exists(self._key(key))
        )

    def ttl(self, key: str) -> int:

        return self.client.ttl(self._key(key))
