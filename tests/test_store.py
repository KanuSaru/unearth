"""The card store under the memory cache: cards survive a restart, and a failing
database never fails an answer."""

import asyncio
import os
import time

import pytest

import httpx
from fastapi.testclient import TestClient

from app.config import settings
from app.main import WRITES, app
from app.store import PostgresStore
from tests.test_api import client  # noqa: F401  (the fixture, with Wiktionary mocked)


class FakeStore:
    def __init__(self, fail: bool = False) -> None:
        self.rows: dict = {}
        self.reads: list = []
        self.fail = fail

    async def get_many(self, keys):
        self.reads.append(list(keys))
        return {} if self.fail else {k: self.rows[k] for k in keys if k in self.rows}

    async def put(self, key, engine, card):
        if not self.fail:
            self.rows[key] = card

    async def close(self):
        pass


def settle():
    """Waits for the background writes (they run on the TestClient's event loop)."""
    for _ in range(100):
        if not WRITES:
            return
        time.sleep(0.01)


def test_a_model_card_is_stored_and_read_back_after_a_restart(client):
    store = FakeStore()
    app.state.store = store
    first = client.post("/api/analyze", json={"text": "president", "lang": "en"}).json()
    settle()
    assert ("president", "en", "es") in store.rows
    assert "corrected_from" not in store.rows[("president", "en", "es")]
    assert len(client.messages.calls) == 1

    app.state.results.clear()  # a restart: memory is empty
    again = client.post("/api/analyze", json={"text": "president", "lang": "en"}).json()
    assert len(client.messages.calls) == 1  # no second model call
    assert again["words"]["president"] == first["words"]["president"]
    client.post("/api/analyze", json={"text": "president", "lang": "en"})
    assert len(store.reads) == 2  # then memory answers again


def test_wiktionary_only_cards_are_not_stored(client, monkeypatch):
    monkeypatch.setattr(settings, "analyzer", "wiktionary")
    store = FakeStore()
    app.state.store = store
    client.post("/api/analyze", json={"text": "president", "lang": "en"})
    settle()
    assert store.rows == {}


def test_a_stored_card_of_an_older_shape_is_analysed_again(client):
    store = FakeStore()
    store.rows[("president", "en", "es")] = {"word": "president", "unexpected": True}
    app.state.store = store
    data = client.post("/api/analyze", json={"text": "president", "lang": "en"}).json()
    assert data["words"]["president"]["engine"] == "claude" and len(client.messages.calls) == 1


def test_a_failing_store_is_only_a_miss(client):
    app.state.store = FakeStore(fail=True)
    response = client.post("/api/analyze", json={"text": "president", "lang": "en"})
    assert response.status_code == 200 and response.json()["words"]["president"]["engine"] == "claude"


@pytest.mark.skipif(not os.environ.get("TEST_DATABASE_URL"), reason="needs TEST_DATABASE_URL (a throwaway Postgres)")
def test_postgres_store_round_trip():
    async def run():
        store = await PostgresStore.connect(os.environ["TEST_DATABASE_URL"], ttl_days=1)
        key = ("zzz-test-word", "en", "es")
        await store.put(key, "gemini", {"word": "zzz-test-word", "ñ": "sí"})
        got = await store.get_many([key, ("absent", "en", "es")])
        await store._pool.execute("DELETE FROM cards WHERE word = $1", key[0])
        await store.close()
        return got

    assert asyncio.run(run()) == {("zzz-test-word", "en", "es"): {"word": "zzz-test-word", "ñ": "sí"}}


def test_a_card_made_while_wiktionary_failed_is_not_stored(client):
    store = FakeStore()
    app.state.store = store
    client.router.en.side_effect = None
    client.router.en.return_value = httpx.Response(500)
    data = client.post("/api/analyze", json={"text": "president", "lang": "en"}).json()
    settle()
    assert data["words"]["president"]["engine"] == "claude" and store.rows == {}


def test_streamed_answers_are_stored_too(client, monkeypatch):
    monkeypatch.setattr(settings, "analyzer", "auto")
    store = FakeStore()
    app.state.store = store
    client.post("/api/analyze", json={"text": "president", "lang": "en", "stream": True})
    settle()
    assert ("president", "en", "es") in store.rows


def test_a_database_that_fails_to_connect_leaves_memory_only(monkeypatch):
    async def refuse(*args, **kwargs):
        raise OSError("connection refused")

    monkeypatch.setattr(settings, "database_url", "postgresql://nobody@127.0.0.1:1/none")
    monkeypatch.setattr(PostgresStore, "connect", classmethod(lambda cls, *a, **k: refuse()))
    with TestClient(app) as test_client:
        assert app.state.store is None
        assert test_client.get("/health").status_code == 200


class BrokenPool:
    def __init__(self) -> None:
        self.fetches = 0

    async def fetch(self, *args):
        self.fetches += 1
        raise OSError("server closed the connection")

    async def execute(self, *args):
        raise OSError("server closed the connection")


def test_postgres_store_failures_are_misses_and_pause_reads():
    pool = BrokenPool()
    store = PostgresStore(pool, ttl_days=1, pause=60)

    async def run():
        first = await store.get_many([("a", "en", "es")])
        second = await store.get_many([("a", "en", "es")])
        await store.put(("a", "en", "es"), "gemini", {"word": "a"})  # logged, not raised
        return first, second

    assert asyncio.run(run()) == ({}, {})
    assert pool.fetches == 1  # the second read was skipped
