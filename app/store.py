"""Cards kept in Postgres, so a word analysed once is never paid for again.

The in-memory cache answers first; this store is the layer under it that
survives restarts (Render's free plan sleeps after 15 idle minutes and loses
memory). It holds only the models' cards, as JSON, keyed by word, language
and interface language, the same key as the memory cache.

Without DATABASE_URL the app runs on memory alone. A failing database is
never an error for the reader: a read that fails is a miss, a write that
fails is logged and dropped.
"""

import asyncio
import json
import logging
import time
from typing import Protocol

log = logging.getLogger("unearth.store")

# Bump when a stored card would no longer fit WordResult or the prompt changes
# enough that old answers should be rebuilt: older rows are then ignored.
CARD_VERSION = 1

SCHEMA = """
CREATE TABLE IF NOT EXISTS cards (
    word text NOT NULL,
    lang text NOT NULL,
    ui text NOT NULL,
    version int NOT NULL,
    engine text NOT NULL,
    card jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (word, lang, ui, version)
)
"""

Key = tuple[str, str, str]  # word, lang, ui


class Store(Protocol):
    async def get_many(self, keys: list[Key]) -> dict[Key, dict]: ...
    async def put(self, key: Key, engine: str, card: dict) -> None: ...
    async def close(self) -> None: ...


class PostgresStore:
    """Cards in a Postgres table, read in one query per request.

    Reads are short (``timeout``): a slow database must not hold the answer or
    a word page's summary. After a failed read the store is skipped for
    ``pause`` seconds, so a database that hangs costs one wait, not one per request.
    """

    def __init__(self, pool, ttl_days: int, timeout: float = 1.5, pause: float = 60.0) -> None:
        self._pool = pool
        self._ttl_days = ttl_days
        self._timeout = timeout
        self._pause = pause
        self._paused_until = 0.0

    @classmethod
    async def connect(cls, url: str, ttl_days: int, timeout: float = 1.5) -> "PostgresStore":
        """Opens the pool, creates the table and drops expired or outdated cards."""
        import asyncpg  # only needed with a database

        # statement_cache_size=0: safe behind a transaction pooler (Neon's -pooler host).
        pool = await asyncpg.create_pool(url, min_size=0, max_size=4, statement_cache_size=0, timeout=10)
        try:
            async with pool.acquire() as conn:
                await conn.execute(SCHEMA)
                await conn.execute(
                    "DELETE FROM cards WHERE version <> $1 OR created_at < now() - make_interval(days => $2)",
                    CARD_VERSION, ttl_days,
                )
        except BaseException:
            await pool.close()
            raise
        return cls(pool, ttl_days, timeout)

    async def get_many(self, keys: list[Key]) -> dict[Key, dict]:
        if not keys or time.monotonic() < self._paused_until:
            return {}
        try:
            async with asyncio.timeout(self._timeout):
                rows = await self._pool.fetch(
                    """SELECT c.word, c.lang, c.ui, c.card FROM cards c
                       JOIN unnest($1::text[], $2::text[], $3::text[]) AS k(word, lang, ui)
                         ON c.word = k.word AND c.lang = k.lang AND c.ui = k.ui
                       WHERE c.version = $4 AND c.created_at > now() - make_interval(days => $5)""",
                    [k[0] for k in keys], [k[1] for k in keys], [k[2] for k in keys], CARD_VERSION, self._ttl_days,
                )
        except Exception:
            self._paused_until = time.monotonic() + self._pause
            log.warning("Card store read failed; skipped for %.0f s", self._pause, exc_info=True)
            return {}
        return {(r["word"], r["lang"], r["ui"]): json.loads(r["card"]) for r in rows}

    async def put(self, key: Key, engine: str, card: dict) -> None:
        try:
            async with asyncio.timeout(self._timeout * 3):
                await self._pool.execute(
                    """INSERT INTO cards (word, lang, ui, version, engine, card) VALUES ($1, $2, $3, $4, $5, $6)
                       ON CONFLICT (word, lang, ui, version)
                       DO UPDATE SET engine = EXCLUDED.engine, card = EXCLUDED.card, created_at = now()""",
                    *key, CARD_VERSION, engine, json.dumps(card, ensure_ascii=False),
                )
        except Exception:
            log.warning("Card store write failed for %r", key, exc_info=True)

    async def close(self) -> None:
        await self._pool.close()
