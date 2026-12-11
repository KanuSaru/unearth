import httpx
import pytest
import respx
from fastapi.testclient import TestClient

from app.config import settings
from app.etymology import Etymologist
from app.main import app
from app.rate_limit import daily_budget, limiter
from app.wiktionary import EN_SITE, ES_SITE
from tests import wikitext as wt
from tests.conftest import make_analysis

PAGES = {"president": wt.PRESIDENT, "corriendo": wt.CORRIENDO, "correr": wt.CORRER_EN, "animal": wt.ANIMAL}


@pytest.fixture
def client(fake_claude):
    fake, messages = fake_claude
    limiter.reset()
    daily_budget.reset()
    with respx.mock(assert_all_called=False) as router:
        router.en = router.get(f"https://{EN_SITE}/w/api.php").mock(
            side_effect=lambda r: httpx.Response(200, json=wt.query_response({t: PAGES.get(t) for t in r.url.params["titles"].split("|")}))
        )
        router.get(f"https://{ES_SITE}/w/api.php").mock(
            side_effect=lambda r: httpx.Response(200, json=wt.query_response({t: wt.CORRER_ES if t == "correr" else None for t in r.url.params["titles"].split("|")}))
        )
        router.route(host="testserver").pass_through()
        with TestClient(app) as test_client:
            app.state.etymologist = Etymologist(fake, "claude-opus-5-5")
            test_client.messages = messages
            test_client.router = router
            yield test_client


def test_health_and_page(client):
    assert client.get("/health").json() == {"status": "ok"}
    page = client.get("/")
    assert page.status_code == 200 and 'id="q"' in page.text
    assert client.get("/static/app.js").status_code == 200


def test_analyze_a_sentence(client):
    client.messages.analyses["corriendo"] = make_analysis("corriendo", [("corr", "root"), ("iendo", "ending")], lemma="correr")
    response = client.post("/api/analyze", json={"text": "El niño sigue corriendo", "lang": "es", "ui": "es"})
    assert response.status_code == 200, response.text
    data = response.json()
    assert [t["analyzed"] for t in data["tokens"]] == [False, True, True, True]
    word = data["words"]["corriendo"]
    assert [p["segment"] for p in word["parts"]] == ["corr", "iendo"]
    assert word["language"] == "es"
    assert [s["url"] for s in word["sources"]] == [
        "https://en.wiktionary.org/wiki/correr#Spanish",
        "https://es.wiktionary.org/wiki/correr#Espa%C3%B1ol",
    ]
    assert data["language"] == "es" and data["truncated"] is False and data["missing"] == []
    assert len(client.messages.calls) == 1  # one Claude call for the whole sentence


def test_results_are_cached(client):
    body = {"text": "president", "lang": "auto", "ui": "en"}
    assert client.post("/api/analyze", json=body).json()["words"]["president"]["language"] == "en"
    client.post("/api/analyze", json=body)
    assert len(client.messages.calls) == 1


def test_words_past_the_limit_are_not_analysed(client, monkeypatch):
    monkeypatch.setattr(settings, "max_words", 2)
    data = client.post("/api/analyze", json={"text": "alpha beta gamma", "lang": "en"}).json()
    assert data["truncated"] is True and set(data["words"]) == {"alpha", "beta"}
    assert data["tokens"][2]["analyzed"] is False


@pytest.mark.parametrize(("text", "status", "code"), [("   ", 422, "empty"), ("x" * 201, 422, "too_long"), ("123 !!", 422, "no_words")])
def test_bad_input(client, text, status, code):
    response = client.post("/api/analyze", json={"text": text})
    assert response.status_code == status and response.json()["detail"] == code


def test_rate_limit(client, monkeypatch):
    monkeypatch.setattr(settings, "rate_limit_requests", 2)
    codes = [client.post("/api/analyze", json={"text": "president"}).status_code for _ in range(3)]
    assert codes == [200, 200, 429]


def test_daily_cap_on_claude_calls(client, monkeypatch):
    monkeypatch.setattr(settings, "daily_llm_calls", 1)
    assert client.post("/api/analyze", json={"text": "president"}).status_code == 200
    assert client.post("/api/analyze", json={"text": "president"}).status_code == 200  # cached: no call spent
    response = client.post("/api/analyze", json={"text": "animal"})
    assert response.status_code == 503 and response.json()["detail"] == "daily_limit"


def test_refusal_is_reported(client):
    client.messages.stop_reason = "refusal"
    response = client.post("/api/analyze", json={"text": "president"})
    assert response.status_code == 502 and response.json()["detail"] == "refused"


def test_a_wiktionary_failure_is_not_cached(client):
    client.router.en.side_effect = None
    client.router.en.return_value = httpx.Response(500)
    first = client.post("/api/analyze", json={"text": "president", "lang": "en"}).json()
    assert first["words"]["president"]["sources"] == []
    assert first["words"]["president"]["sourced"] is False  # no entry: never "sourced"

    client.router.en.side_effect = lambda r: httpx.Response(200, json=wt.query_response({"president": wt.PRESIDENT}))
    second = client.post("/api/analyze", json={"text": "president", "lang": "en"}).json()
    assert len(client.messages.calls) == 2 and second["words"]["president"]["sources"]


def test_non_words_are_cached_too(client):
    client.messages.analyses["qzxa"] = make_analysis("qzxa", is_word=False, parts=[])
    for _ in range(2):
        client.post("/api/analyze", json={"text": "qzxa", "lang": "en"})
    assert len(client.messages.calls) == 1


def test_daily_cap_per_ip(client, monkeypatch):
    monkeypatch.setattr(settings, "daily_requests_per_ip", 2)
    codes = [client.post("/api/analyze", json={"text": "president"}).status_code for _ in range(3)]
    assert codes == [200, 200, 429]


def test_forged_forwarded_for_entries_share_the_real_clients_bucket(client, monkeypatch):
    monkeypatch.setattr(settings, "trusted_proxy_hops", 1)
    monkeypatch.setattr(settings, "rate_limit_requests", 2)
    codes = [
        client.post("/api/analyze", json={"text": "president"}, headers={"X-Forwarded-For": f"10.0.0.{i}, 203.0.113.7"}).status_code
        for i in range(3)
    ]
    assert codes == [200, 200, 429]
    other = client.post("/api/analyze", json={"text": "president"}, headers={"X-Forwarded-For": "203.0.113.8"})
    assert other.status_code == 200


def test_oversized_bodies_are_rejected_by_the_schema(client):
    assert client.post("/api/analyze", json={"text": "x" * 5000}).status_code == 422


def test_idle_rate_limit_keys_are_forgotten(monkeypatch):
    from app.rate_limit import RateLimiter

    clock = [1000.0]
    monkeypatch.setattr("app.rate_limit.time.monotonic", lambda: clock[0])
    rl = RateLimiter()
    rl.hit("a", 5, 10)
    clock[0] += 100  # past the window and the sweep interval
    rl.hit("b", 5, 10)
    assert len(rl) == 1
