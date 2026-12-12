import json
import time

import httpx
import pytest
import respx
from fastapi.testclient import TestClient

from app.config import settings
from app.etymology import Etymologist, EtymologyError
from app.main import app
from app.rate_limit import daily_budget, limiter
from app.wiktionary import EN_SITE, ES_SITE
from tests import wikitext as wt
from tests.conftest import make_analysis

PAGES = {"president": wt.PRESIDENT, "corriendo": wt.CORRIENDO, "correr": wt.CORRER_EN, "animal": wt.ANIMAL}


def wiki(pages):
    """A MediaWiki API mock: the given pages, and no fuzzy-search matches."""

    def respond(request):
        if request.url.params.get("action") == "opensearch":
            return httpx.Response(200, json=[request.url.params["search"], [], [], []])
        return httpx.Response(200, json=wt.query_response({t: pages(t) for t in request.url.params["titles"].split("|")}))

    return respond


@pytest.fixture
def client(fake_claude, monkeypatch):
    fake, messages = fake_claude
    limiter.reset()
    daily_budget.reset()
    monkeypatch.setattr(settings, "analyzer", "claude")  # the auto and wiktionary modes have tests of their own
    monkeypatch.setattr(settings, "database_url", None)  # never a real database, whatever a local .env says
    with respx.mock(assert_all_called=False) as router:
        router.en = router.get(f"https://{EN_SITE}/w/api.php").mock(side_effect=wiki(PAGES.get))
        router.get(f"https://{ES_SITE}/w/api.php").mock(side_effect=wiki(lambda t: wt.CORRER_ES if t == "correr" else None))
        router.route(host="testserver").pass_through()
        with TestClient(app) as test_client:
            app.state.etymologist = Etymologist(fake, "claude-opus-5-5")
            app.state.gemini = None  # whatever a local .env says; Gemini tests set their own
            app.state.store = None  # likewise for DATABASE_URL; store tests set a fake
            app.state.paused_until = {"claude": 0.0, "gemini": 0.0}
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


# --- Without Claude --------------------------------------------------------------
NO_CREDENTIALS = TypeError("Could not resolve authentication method")  # what the SDK raises


def test_wiktionary_mode_never_calls_claude(client, monkeypatch):
    monkeypatch.setattr(settings, "analyzer", "wiktionary")
    data = client.post("/api/analyze", json={"text": "El niño sigue corriendo", "lang": "es", "ui": "es"}).json()
    word = data["words"]["corriendo"]
    assert word["engine"] == "wiktionary"
    assert [(p["segment"], p["kind"]) for p in word["parts"]] == [("corr", "root"), ("iendo", "ending")]
    assert word["sources"] and word["sourced"]
    assert client.messages.calls == [] and daily_budget._count == 0  # no Claude call spent


def test_auto_falls_back_to_wiktionary_and_rests_claude(client, monkeypatch):
    monkeypatch.setattr(settings, "analyzer", "auto")
    client.messages.stop_reason = NO_CREDENTIALS
    body = {"text": "president", "lang": "en", "ui": "en"}

    first = client.post("/api/analyze", json=body)
    assert first.status_code == 200 and first.json()["words"]["president"]["engine"] == "wiktionary"
    client.post("/api/analyze", json=body)
    assert len(client.messages.calls) == 1  # Claude is rested after the failure

    # Once the pause is over and Claude answers, it takes over: the fallback was not cached.
    app.state.paused_until["claude"] = time.monotonic() - 1
    client.messages.stop_reason = "end_turn"
    third = client.post("/api/analyze", json=body).json()
    assert third["words"]["president"]["engine"] == "claude" and len(client.messages.calls) == 2


def test_auto_falls_back_on_a_refusal_without_resting_claude(client, monkeypatch):
    monkeypatch.setattr(settings, "analyzer", "auto")
    client.messages.stop_reason = "refusal"
    response = client.post("/api/analyze", json={"text": "president", "lang": "en"})
    assert response.json()["words"]["president"]["engine"] == "wiktionary"
    client.post("/api/analyze", json={"text": "president", "lang": "en"})
    assert len(client.messages.calls) == 2


def test_auto_answers_from_wiktionary_once_the_daily_budget_is_spent(client, monkeypatch):
    monkeypatch.setattr(settings, "analyzer", "auto")
    monkeypatch.setattr(settings, "daily_llm_calls", 1)
    client.post("/api/analyze", json={"text": "president", "lang": "en"})
    response = client.post("/api/analyze", json={"text": "animal", "lang": "en"})
    assert response.status_code == 200 and response.json()["words"]["animal"]["engine"] == "wiktionary"
    assert len(client.messages.calls) == 1


def test_claude_mode_reports_missing_credentials(client):
    client.messages.stop_reason = NO_CREDENTIALS
    response = client.post("/api/analyze", json={"text": "president"})
    assert response.status_code == 503 and response.json()["detail"] == "unavailable"


def test_auto_fills_words_claude_left_out_from_wiktionary(client, monkeypatch):
    monkeypatch.setattr(settings, "analyzer", "auto")
    client.messages.analyses["animal"] = make_analysis("otra")  # an answer for a word not asked: dropped
    data = client.post("/api/analyze", json={"text": "president animal", "lang": "en"}).json()
    assert data["words"]["president"]["engine"] == "claude"
    assert data["words"]["animal"]["engine"] == "wiktionary" and data["missing"] == []


def test_a_misspelt_word_is_analysed_as_the_word_meant(client, monkeypatch):
    monkeypatch.setattr(settings, "analyzer", "wiktionary")
    monkeypatch.setitem(PAGES, "presidente", wt.PRESIDENTE_EN)
    monkeypatch.setitem(PAGES, "presidir", wt.PRESIDIR_EN)
    monkeypatch.setitem(PAGES, "presidnete", "==Spanish==\n===Noun===\n# {{misspelling of|es|presidente}}\n")
    data = client.post("/api/analyze", json={"text": "el presidnete", "lang": "es", "ui": "es"}).json()
    assert data["corrections"] == {"presidnete": "presidente"}
    assert data["tokens"][1] == {"text": "presidnete", "analyzed": True, "key": "presidente"}
    word = data["words"]["presidente"]
    assert word["corrected_from"] == "presidnete" and [p["segment"] for p in word["parts"]] == ["presid", "ente"]
    # Typed right, the same word carries no correction.
    assert client.post("/api/analyze", json={"text": "presidente", "lang": "es"}).json()["words"]["presidente"]["corrected_from"] is None


@pytest.mark.parametrize("path", ["/w/árbol", "/w/el%20presidente", "/w/a/b"])
def test_word_addresses_serve_the_page(client, path):
    page = client.get(path)
    assert page.status_code == 200 and 'id="q"' in page.text


def test_a_word_typed_both_ways_is_not_marked_as_corrected(client, monkeypatch):
    monkeypatch.setattr(settings, "analyzer", "wiktionary")
    monkeypatch.setitem(PAGES, "presidente", wt.PRESIDENTE_EN)
    monkeypatch.setitem(PAGES, "presidnete", "==Spanish==\n===Noun===\n# {{misspelling of|es|presidente}}\n")
    data = client.post("/api/analyze", json={"text": "presidnete presidente", "lang": "es"}).json()
    assert data["corrections"] == {"presidnete": "presidente"}
    assert list(data["words"]) == ["presidente"] and data["words"]["presidente"]["corrected_from"] is None


def test_a_word_of_the_other_language_is_analysed_as_typed_with_a_suggestion(client, monkeypatch):
    monkeypatch.setattr(settings, "analyzer", "wiktionary")
    monkeypatch.setitem(PAGES, "arbol", "==English==\n===Etymology===\nFrom chile de arbol.\n\n===Noun===\n# A chili pepper.\n")
    monkeypatch.setitem(PAGES, "árbol", "==Spanish==\n===Etymology===\n{{inh|es|la|arbor}}\n\n===Noun===\n# tree\n")
    data = client.post("/api/analyze", json={"text": "arbol", "lang": "auto", "ui": "es"}).json()
    assert data["corrections"] == {}
    word = data["words"]["arbol"]
    assert word["language"] == "en" and word["suggestion"] == {"word": "árbol", "language": "es"}


class FakeGemini:
    """Stands in for GeminiEtymologist: records calls, answers or fails as told."""

    def __init__(self, error: str | None = None) -> None:
        self.calls = 0
        self.error = error

    async def analyze(self, words, ui):
        self.calls += 1
        if self.error:
            raise EtymologyError(self.error)
        return {w.word: make_analysis(w.word) for w in words}


def test_auto_tries_gemini_when_claude_fails_and_rests_claude(client, monkeypatch):
    monkeypatch.setattr(settings, "analyzer", "auto")
    client.messages.stop_reason = NO_CREDENTIALS
    app.state.gemini = gemini = FakeGemini()
    body = {"text": "president", "lang": "en", "ui": "en"}
    assert client.post("/api/analyze", json=body).json()["words"]["president"]["engine"] == "gemini"
    assert len(client.messages.calls) == 1 and gemini.calls == 1
    # Gemini's answer is cached, and Claude is skipped while it rests.
    client.post("/api/analyze", json=body)
    data = client.post("/api/analyze", json={"text": "animal", "lang": "en", "ui": "en"}).json()
    assert data["words"]["animal"]["engine"] == "gemini"
    assert len(client.messages.calls) == 1 and gemini.calls == 2


def test_auto_falls_back_to_wiktionary_when_both_models_fail(client, monkeypatch):
    monkeypatch.setattr(settings, "analyzer", "auto")
    client.messages.stop_reason = NO_CREDENTIALS
    app.state.gemini = FakeGemini("busy")
    data = client.post("/api/analyze", json={"text": "president", "lang": "en", "ui": "en"}).json()
    assert data["words"]["president"]["engine"] == "wiktionary"
    assert app.state.paused_until["claude"] > time.monotonic() and app.state.paused_until["gemini"] > time.monotonic()


def test_a_gemini_refusal_falls_back_without_resting_it(client, monkeypatch):
    monkeypatch.setattr(settings, "analyzer", "auto")
    client.messages.stop_reason = NO_CREDENTIALS
    app.state.gemini = FakeGemini("refused")
    assert client.post("/api/analyze", json={"text": "president", "lang": "en"}).json()["words"]["president"]["engine"] == "wiktionary"
    assert app.state.paused_until["gemini"] == 0.0


def test_gemini_mode_uses_only_gemini_and_reports_its_errors(client, monkeypatch):
    monkeypatch.setattr(settings, "analyzer", "gemini")
    response = client.post("/api/analyze", json={"text": "president", "lang": "en"})
    assert response.status_code == 503 and response.json()["detail"] == "unavailable"  # no key set
    app.state.gemini = FakeGemini()
    assert client.post("/api/analyze", json={"text": "president", "lang": "en"}).json()["words"]["president"]["engine"] == "gemini"
    assert client.messages.calls == []
    app.state.gemini = FakeGemini("busy")
    response = client.post("/api/analyze", json={"text": "animal", "lang": "en"})
    assert response.status_code == 503 and response.json()["detail"] == "busy"


def test_a_rate_limited_model_is_skipped_briefly_and_a_dead_one_for_longer(client, monkeypatch):
    monkeypatch.setattr(settings, "analyzer", "auto")
    client.messages.stop_reason = NO_CREDENTIALS
    gemini = app.state.gemini = FakeGemini("busy")
    client.post("/api/analyze", json={"text": "president", "lang": "en"})
    now = time.monotonic()
    assert app.state.paused_until["claude"] - now > 500  # no credentials: CLAUDE_RETRY_SECONDS
    assert 0 < app.state.paused_until["gemini"] - now <= 60  # rate limited: a minute
    # Once the pause is over, Gemini is tried again; Claude stays skipped.
    app.state.paused_until["gemini"] = now - 1
    gemini.error = None
    assert client.post("/api/analyze", json={"text": "animal", "lang": "en"}).json()["words"]["animal"]["engine"] == "gemini"
    assert len(client.messages.calls) == 1


def test_claude_mode_never_calls_gemini(client, monkeypatch):
    app.state.gemini = gemini = FakeGemini()
    client.post("/api/analyze", json={"text": "president", "lang": "en"})
    assert gemini.calls == 0 and len(client.messages.calls) == 1


def lines(response):
    return [json.loads(line) for line in response.text.splitlines() if line]


def test_stream_sends_wiktionary_first_then_the_models_answer(client, monkeypatch):
    monkeypatch.setattr(settings, "analyzer", "auto")
    client.messages.stop_reason = NO_CREDENTIALS
    app.state.gemini = FakeGemini()
    response = client.post("/api/analyze", json={"text": "president", "lang": "en", "stream": True})
    assert response.headers["content-type"].startswith("application/x-ndjson")
    quick, final = lines(response)
    assert quick["final"] is False and quick["words"]["president"]["engine"] == "wiktionary"
    assert final["final"] is True and final["words"]["president"]["engine"] == "gemini"
    # Cached now: a single, final line.
    again = lines(client.post("/api/analyze", json={"text": "president", "lang": "en", "stream": True}))
    assert len(again) == 1 and again[0]["final"] and again[0]["words"]["president"]["engine"] == "gemini"


def test_stream_sends_one_line_when_no_model_will_answer(client, monkeypatch):
    monkeypatch.setattr(settings, "analyzer", "wiktionary")
    (only,) = lines(client.post("/api/analyze", json={"text": "president", "lang": "en", "stream": True}))
    assert only["final"] is True and only["words"]["president"]["engine"] == "wiktionary"


def test_stream_reports_input_errors_as_plain_json(client):
    response = client.post("/api/analyze", json={"text": "   ", "stream": True})
    assert response.status_code == 422 and response.json()["detail"] == "empty"


def test_strict_mode_errors_come_before_the_stream(client):
    client.messages.stop_reason = NO_CREDENTIALS  # ANALYZER=claude in this fixture
    response = client.post("/api/analyze", json={"text": "president", "lang": "en", "stream": True})
    assert response.status_code == 503 and response.json()["detail"] == "unavailable"


def test_stream_survives_a_failing_template_parser(client, monkeypatch):
    monkeypatch.setattr(settings, "analyzer", "auto")
    client.messages.stop_reason = NO_CREDENTIALS
    app.state.gemini = FakeGemini()

    async def broken(words, ui):
        raise KeyError("odd wikitext")

    monkeypatch.setattr(app.state.analyst, "analyze", broken)
    (only,) = lines(client.post("/api/analyze", json={"text": "president", "lang": "en", "stream": True}))
    assert only["final"] is True and only["words"]["president"]["engine"] == "gemini"


def test_stream_keeps_the_quick_cards_when_the_model_step_crashes(client, monkeypatch):
    monkeypatch.setattr(settings, "analyzer", "auto")
    client.messages.stop_reason = NO_CREDENTIALS

    class Crashing(FakeGemini):
        async def analyze(self, words, ui):
            self.calls += 1
            raise RuntimeError("bug")

    app.state.gemini = gemini = Crashing()
    quick, final = lines(client.post("/api/analyze", json={"text": "president", "lang": "en", "stream": True}))
    assert quick["final"] is False and final["final"] is True
    assert final["words"]["president"]["engine"] == "wiktionary"
    # The quick cards were not cached: the next search asks the model again.
    lines(client.post("/api/analyze", json={"text": "president", "lang": "en", "stream": True}))
    assert gemini.calls == 2


def test_a_word_cut_wrong_by_the_model_comes_from_wiktionary(client, monkeypatch):
    monkeypatch.setattr(settings, "analyzer", "auto")
    client.messages.analyses["president"] = make_analysis("president", [("pre", "prefix"), ("siding", "root")])
    data = client.post("/api/analyze", json={"text": "president animal", "lang": "en"}).json()
    assert data["words"]["president"]["engine"] == "wiktionary" and data["words"]["animal"]["engine"] == "claude"


def test_exact_analyses_the_words_as_typed(client, monkeypatch):
    """A coinage or slang word one letter from a real word is not swapped for it."""
    monkeypatch.setattr(settings, "analyzer", "wiktionary")
    monkeypatch.setitem(PAGES, "presidente", wt.PRESIDENTE_EN)
    monkeypatch.setitem(PAGES, "presidnete", "==Spanish==\n===Noun===\n# {{misspelling of|es|presidente}}\n")
    data = client.post("/api/analyze", json={"text": "presidnete", "lang": "es", "exact": True}).json()
    assert data["corrections"] == {} and list(data["words"]) == ["presidnete"]
    assert data["words"]["presidnete"]["corrected_from"] is None
