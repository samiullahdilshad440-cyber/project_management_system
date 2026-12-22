"""Redis is used for: WebSocket fan-out across workers (pub/sub), online presence,
OAuth state (CSRF) and caching of the supervisor directory."""

import logging

import redis.asyncio as aioredis

from .config import get_settings

log = logging.getLogger("fyp.redis")
_redis: aioredis.Redis | None = None


def r() -> aioredis.Redis:
    assert _redis is not None, "Redis not connected"
    return _redis


async def connect_redis() -> None:
    global _redis
    url = get_settings().redis_url
    if url:
        try:
            client = aioredis.from_url(url, decode_responses=True)
            await client.ping()
            _redis = client
            log.info("Connected to Redis at %s", url)
            return
        except Exception as exc:  # noqa: BLE001
            log.warning("Redis unavailable (%s); using in-process fakeredis. Fine for one dev worker only.", exc)
    from fakeredis import FakeAsyncRedis

    _redis = FakeAsyncRedis(decode_responses=True)


async def close_redis() -> None:
    if _redis is not None:
        await _redis.aclose()
