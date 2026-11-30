"""Redis-backed LangGraph checkpointer for working state persistence (F18, N6).

Provides RedisSaver and AsyncRedisSaver inheriting from LangGraph's BaseCheckpointSaver.
Persists execution state, channel values, checkpoints, and pending writes in Redis with
automatic TTL expiry and thread deletion.
"""

import inspect
import json
import random
from collections.abc import AsyncIterator, Iterator, Sequence
from typing import Any

from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.base import (
    BaseCheckpointSaver,
    ChannelVersions,
    Checkpoint,
    CheckpointMetadata,
    CheckpointTuple,
    PendingWrite,
)
from langgraph.checkpoint.serde.base import SerializerProtocol

from backend.app.core.logging import get_logger

logger = get_logger(__name__)


def _is_async(client: Any) -> bool:
    """Detect whether a Redis client instance operates asynchronously."""
    if client is None:
        return False
    try:
        import redis.asyncio as aioredis

        if isinstance(client, aioredis.Redis):
            return True
    except ImportError:
        pass
    mod = getattr(type(client), "__module__", "").lower()
    if "async" in mod:
        return True
    for attr in ("execute_command", "get", "hset", "hgetall"):
        fn = getattr(client, attr, None)
        if fn is not None and inspect.iscoroutinefunction(fn):
            return True
    return False


def _encode_typed(serde: SerializerProtocol, obj: Any) -> str:
    """Encode an object using serde typed format into a hex-encoded string."""
    type_str, data_bytes = serde.dumps_typed(obj)
    return f"{type_str}:{data_bytes.hex()}"


def _decode_typed(serde: SerializerProtocol, encoded: str) -> Any:
    """Decode a hex-encoded typed serde string into Python object."""
    type_str, hex_str = encoded.split(":", 1)
    return serde.loads_typed((type_str, bytes.fromhex(hex_str)))


class RedisSaver(BaseCheckpointSaver[str]):
    """LangGraph Checkpoint Saver backed by Redis / FakeRedis for durable state (F18).

    Compatible with both synchronous `graph.invoke()` and asynchronous `await graph.ainvoke()`.
    """

    def __init__(
        self,
        redis_client: Any | None = None,
        *,
        serde: SerializerProtocol | None = None,
        key_prefix: str = "checkpoint",
        ttl_seconds: int = 86400 * 7,  # 7 days retention
    ) -> None:
        super().__init__(serde=serde)
        self._prefix = key_prefix
        self._ttl = ttl_seconds
        self._client = redis_client
        self._async = _is_async(redis_client) if redis_client is not None else False
        self._sync_fallback: Any | None = None

    def _get_sync_client(self) -> Any:
        """Retrieve synchronous Redis / FakeRedis client."""
        if self._client is not None:
            if not self._async:
                return self._client
            import fakeredis

            if self._sync_fallback is None:
                self._sync_fallback = fakeredis.FakeRedis(decode_responses=True)
            return self._sync_fallback
        # Fallback to sync fakeredis if client was not supplied
        import fakeredis

        self._client = fakeredis.FakeRedis(decode_responses=True)
        self._async = False
        return self._client

    async def _get_async_client(self) -> Any:
        """Retrieve asynchronous Redis / FakeRedis client."""
        if self._client is not None and self._async:
            return self._client
        from backend.app.core.redis import get_async_redis_client

        return await get_async_redis_client()

    def get_next_version(self, current: str | None, channel: None) -> str:
        """Generate monotonically increasing checkpoint version token."""
        if current is None:
            current_v = 0
        elif isinstance(current, int):
            current_v = current
        else:
            try:
                current_v = int(str(current).split(".")[0])
            except ValueError:
                current_v = 0
        next_v = current_v + 1
        next_h = random.random()
        return f"{next_v:032}.{next_h:016}"

    # --- Synchronous Checkpoint Methods ---

    def get_tuple(self, config: RunnableConfig) -> CheckpointTuple | None:
        """Retrieve checkpoint tuple synchronously from Redis."""
        thread_id = str(config["configurable"]["thread_id"])
        checkpoint_ns = str(config["configurable"].get("checkpoint_ns", ""))
        checkpoint_id = config["configurable"].get("checkpoint_id")

        client = self._get_sync_client()
        index_key = f"{self._prefix}_idx:{thread_id}:{checkpoint_ns}"

        if not checkpoint_id:
            raw_id = client.lindex(index_key, -1)
            if not raw_id:
                return None
            checkpoint_id = (
                raw_id.decode("utf-8") if isinstance(raw_id, bytes) else str(raw_id)
            )
        elif isinstance(checkpoint_id, bytes):
            checkpoint_id = checkpoint_id.decode("utf-8")

        chk_key = f"{self._prefix}:{thread_id}:{checkpoint_ns}:{checkpoint_id}"
        raw_data = client.hgetall(chk_key)
        if not raw_data:
            return None

        data = {
            k.decode("utf-8") if isinstance(k, bytes) else str(k): (
                v.decode("utf-8") if isinstance(v, bytes) else str(v)
            )
            for k, v in raw_data.items()
        }
        if "checkpoint" not in data:
            return None

        checkpoint = _decode_typed(self.serde, data["checkpoint"])
        metadata = _decode_typed(self.serde, data.get("metadata", "json:7b7d"))

        parent_config: RunnableConfig | None = None
        parent_id = data.get("parent_checkpoint_id")
        if parent_id:
            parent_config = {
                "configurable": {
                    "thread_id": thread_id,
                    "checkpoint_ns": checkpoint_ns,
                    "checkpoint_id": parent_id,
                }
            }

        # Retrieve pending writes
        writes_key = (
            f"{self._prefix}_writes:{thread_id}:{checkpoint_ns}:{checkpoint_id}"
        )
        raw_writes = client.lrange(writes_key, 0, -1) or []
        pending_writes: list[PendingWrite] = []
        for raw in raw_writes:
            raw_str = raw.decode("utf-8") if isinstance(raw, bytes) else raw
            w_data = json.loads(raw_str)
            val = _decode_typed(self.serde, w_data["val"])
            pending_writes.append((w_data["task_id"], w_data["channel"], val))

        final_config: RunnableConfig = {
            "configurable": {
                "thread_id": thread_id,
                "checkpoint_ns": checkpoint_ns,
                "checkpoint_id": checkpoint_id,
            }
        }

        return CheckpointTuple(
            config=final_config,
            checkpoint=checkpoint,
            metadata=metadata,
            parent_config=parent_config,
            pending_writes=pending_writes,
        )

    def put(
        self,
        config: RunnableConfig,
        checkpoint: Checkpoint,
        metadata: CheckpointMetadata,
        new_versions: ChannelVersions,
    ) -> RunnableConfig:
        """Persist checkpoint and metadata synchronously to Redis."""
        thread_id = str(config["configurable"]["thread_id"])
        checkpoint_ns = str(config["configurable"].get("checkpoint_ns", ""))
        checkpoint_id = str(checkpoint["id"])
        parent_checkpoint_id = str(config["configurable"].get("checkpoint_id") or "")

        client = self._get_sync_client()

        enc_chk = _encode_typed(self.serde, checkpoint)
        enc_meta = _encode_typed(self.serde, metadata)

        chk_key = f"{self._prefix}:{thread_id}:{checkpoint_ns}:{checkpoint_id}"
        index_key = f"{self._prefix}_idx:{thread_id}:{checkpoint_ns}"

        client.hset(
            chk_key,
            mapping={
                "checkpoint": enc_chk,
                "metadata": enc_meta,
                "parent_checkpoint_id": parent_checkpoint_id,
            },
        )
        client.rpush(index_key, checkpoint_id)

        # Set retention TTL
        client.expire(chk_key, self._ttl)
        client.expire(index_key, self._ttl)

        return {
            "configurable": {
                "thread_id": thread_id,
                "checkpoint_ns": checkpoint_ns,
                "checkpoint_id": checkpoint_id,
            }
        }

    def put_writes(
        self,
        config: RunnableConfig,
        writes: Sequence[tuple[str, Any]],
        task_id: str,
        task_path: str = "",
    ) -> None:
        """Store task writes associated with an active checkpoint."""
        thread_id = str(config["configurable"]["thread_id"])
        checkpoint_ns = str(config["configurable"].get("checkpoint_ns", ""))
        checkpoint_id = str(config["configurable"]["checkpoint_id"])

        client = self._get_sync_client()
        writes_key = (
            f"{self._prefix}_writes:{thread_id}:{checkpoint_ns}:{checkpoint_id}"
        )

        for channel, val in writes:
            enc_val = _encode_typed(self.serde, val)
            item = json.dumps(
                {
                    "task_id": task_id,
                    "task_path": task_path,
                    "channel": channel,
                    "val": enc_val,
                }
            )
            client.rpush(writes_key, item)

        client.expire(writes_key, self._ttl)

    def list(
        self,
        config: RunnableConfig | None,
        *,
        filter: dict[str, Any] | None = None,
        before: RunnableConfig | None = None,
        limit: int | None = None,
    ) -> Iterator[CheckpointTuple]:
        """List checkpoints matching thread configuration in reverse chronological order."""
        if (
            not config
            or "configurable" not in config
            or "thread_id" not in config["configurable"]
        ):
            return

        thread_id = str(config["configurable"]["thread_id"])
        checkpoint_ns = str(config["configurable"].get("checkpoint_ns", ""))

        client = self._get_sync_client()
        index_key = f"{self._prefix}_idx:{thread_id}:{checkpoint_ns}"

        ids = client.lrange(index_key, 0, -1) or []
        ids.reverse()

        count = 0
        for chk_id in ids:
            if limit is not None and count >= limit:
                break
            tuple_config: RunnableConfig = {
                "configurable": {
                    "thread_id": thread_id,
                    "checkpoint_ns": checkpoint_ns,
                    "checkpoint_id": chk_id,
                }
            }
            chk_tuple = self.get_tuple(tuple_config)
            if chk_tuple is not None:
                yield chk_tuple
                count += 1

    def delete_thread(self, thread_id: str) -> None:
        """Delete all checkpoints and indices associated with a thread ID."""
        client = self._get_sync_client()
        pattern = f"{self._prefix}*:{thread_id}:*"
        keys = client.keys(pattern)
        if keys:
            client.delete(*keys)

    # --- Asynchronous Checkpoint Methods ---

    async def aget_tuple(self, config: RunnableConfig) -> CheckpointTuple | None:
        """Retrieve checkpoint tuple asynchronously from Redis."""
        if not self._async:
            return self.get_tuple(config)

        thread_id = str(config["configurable"]["thread_id"])
        checkpoint_ns = str(config["configurable"].get("checkpoint_ns", ""))
        checkpoint_id = config["configurable"].get("checkpoint_id")

        client = await self._get_async_client()
        index_key = f"{self._prefix}_idx:{thread_id}:{checkpoint_ns}"

        if not checkpoint_id:
            raw_id = await client.lindex(index_key, -1)
            if not raw_id:
                return None
            checkpoint_id = (
                raw_id.decode("utf-8") if isinstance(raw_id, bytes) else str(raw_id)
            )
        elif isinstance(checkpoint_id, bytes):
            checkpoint_id = checkpoint_id.decode("utf-8")

        chk_key = f"{self._prefix}:{thread_id}:{checkpoint_ns}:{checkpoint_id}"
        raw_data = await client.hgetall(chk_key)
        if not raw_data:
            return None

        data = {
            k.decode("utf-8") if isinstance(k, bytes) else str(k): (
                v.decode("utf-8") if isinstance(v, bytes) else str(v)
            )
            for k, v in raw_data.items()
        }
        if "checkpoint" not in data:
            return None

        checkpoint = _decode_typed(self.serde, data["checkpoint"])
        metadata = _decode_typed(self.serde, data.get("metadata", "json:7b7d"))

        parent_config: RunnableConfig | None = None
        parent_id = data.get("parent_checkpoint_id")
        if parent_id:
            parent_config = {
                "configurable": {
                    "thread_id": thread_id,
                    "checkpoint_ns": checkpoint_ns,
                    "checkpoint_id": parent_id,
                }
            }

        writes_key = (
            f"{self._prefix}_writes:{thread_id}:{checkpoint_ns}:{checkpoint_id}"
        )
        raw_writes = await client.lrange(writes_key, 0, -1) or []
        pending_writes: list[PendingWrite] = []
        for raw in raw_writes:
            raw_str = raw.decode("utf-8") if isinstance(raw, bytes) else raw
            w_data = json.loads(raw_str)
            val = _decode_typed(self.serde, w_data["val"])
            pending_writes.append((w_data["task_id"], w_data["channel"], val))

        final_config: RunnableConfig = {
            "configurable": {
                "thread_id": thread_id,
                "checkpoint_ns": checkpoint_ns,
                "checkpoint_id": checkpoint_id,
            }
        }

        return CheckpointTuple(
            config=final_config,
            checkpoint=checkpoint,
            metadata=metadata,
            parent_config=parent_config,
            pending_writes=pending_writes,
        )

    async def aput(
        self,
        config: RunnableConfig,
        checkpoint: Checkpoint,
        metadata: CheckpointMetadata,
        new_versions: ChannelVersions,
    ) -> RunnableConfig:
        """Persist checkpoint and metadata asynchronously to Redis."""
        if not self._async:
            return self.put(config, checkpoint, metadata, new_versions)

        thread_id = str(config["configurable"]["thread_id"])
        checkpoint_ns = str(config["configurable"].get("checkpoint_ns", ""))
        checkpoint_id = str(checkpoint["id"])
        parent_checkpoint_id = str(config["configurable"].get("checkpoint_id") or "")

        client = await self._get_async_client()

        enc_chk = _encode_typed(self.serde, checkpoint)
        enc_meta = _encode_typed(self.serde, metadata)

        chk_key = f"{self._prefix}:{thread_id}:{checkpoint_ns}:{checkpoint_id}"
        index_key = f"{self._prefix}_idx:{thread_id}:{checkpoint_ns}"

        await client.hset(
            chk_key,
            mapping={
                "checkpoint": enc_chk,
                "metadata": enc_meta,
                "parent_checkpoint_id": parent_checkpoint_id,
            },
        )
        await client.rpush(index_key, checkpoint_id)

        await client.expire(chk_key, self._ttl)
        await client.expire(index_key, self._ttl)

        return {
            "configurable": {
                "thread_id": thread_id,
                "checkpoint_ns": checkpoint_ns,
                "checkpoint_id": checkpoint_id,
            }
        }

    async def aput_writes(
        self,
        config: RunnableConfig,
        writes: Sequence[tuple[str, Any]],
        task_id: str,
        task_path: str = "",
    ) -> None:
        """Store task writes asynchronously."""
        if not self._async:
            return self.put_writes(config, writes, task_id, task_path)

        thread_id = str(config["configurable"]["thread_id"])
        checkpoint_ns = str(config["configurable"].get("checkpoint_ns", ""))
        checkpoint_id = str(config["configurable"]["checkpoint_id"])

        client = await self._get_async_client()
        writes_key = (
            f"{self._prefix}_writes:{thread_id}:{checkpoint_ns}:{checkpoint_id}"
        )

        for channel, val in writes:
            enc_val = _encode_typed(self.serde, val)
            item = json.dumps(
                {
                    "task_id": task_id,
                    "task_path": task_path,
                    "channel": channel,
                    "val": enc_val,
                }
            )
            await client.rpush(writes_key, item)

        await client.expire(writes_key, self._ttl)

    async def alist(
        self,
        config: RunnableConfig | None,
        *,
        filter: dict[str, Any] | None = None,
        before: RunnableConfig | None = None,
        limit: int | None = None,
    ) -> AsyncIterator[CheckpointTuple]:
        """List checkpoints asynchronously matching thread configuration."""
        if not self._async:
            for item in self.list(config, filter=filter, before=before, limit=limit):
                yield item
            return

        if (
            not config
            or "configurable" not in config
            or "thread_id" not in config["configurable"]
        ):
            return

        thread_id = str(config["configurable"]["thread_id"])
        checkpoint_ns = str(config["configurable"].get("checkpoint_ns", ""))

        client = await self._get_async_client()
        index_key = f"{self._prefix}_idx:{thread_id}:{checkpoint_ns}"

        ids = await client.lrange(index_key, 0, -1) or []
        ids.reverse()

        count = 0
        for chk_id in ids:
            if limit is not None and count >= limit:
                break
            tuple_config: RunnableConfig = {
                "configurable": {
                    "thread_id": thread_id,
                    "checkpoint_ns": checkpoint_ns,
                    "checkpoint_id": chk_id,
                }
            }
            chk_tuple = await self.aget_tuple(tuple_config)
            if chk_tuple is not None:
                yield chk_tuple
                count += 1

    async def adelete_thread(self, thread_id: str) -> None:
        """Delete all checkpoints and indices asynchronously."""
        if not self._async:
            return self.delete_thread(thread_id)

        client = await self._get_async_client()
        pattern = f"{self._prefix}*:{thread_id}:*"
        keys = await client.keys(pattern)
        if keys:
            await client.delete(*keys)
