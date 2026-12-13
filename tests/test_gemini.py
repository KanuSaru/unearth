import asyncio
import json

import httpx
import pytest
import respx

from app.etymology import Analysis, EtymologyError, WordRequest
from app import gemini as gemini_module
from app.gemini import ANALYSIS_SCHEMA, GeminiEtymologist, inline_schema
from tests.conftest import make_analysis

URL = "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.8-flash:generateContent"
WORDS = [WordRequest(word="corriendo", lang="es", lemma="correr", entries=[]), WordRequest(word="zzq", lang="es", lemma="zzq", entries=[])]


def answer(text: str, finish: str = "STOP", **extra) -> dict:
    return {"candidates": [{"content": {"role": "model", "parts": [{"text": text}]}, "finishReason": finish}], **extra}


def run(response, thinking_level="default"):
    async def go():
        async with httpx.AsyncClient() as http:
            gemini = GeminiEtymologist(http, "secret-key", "gemini-3.8-flash", thinking_level=thinking_level)
            return await gemini.analyze(WORDS, "es")

    with respx.mock:
        route = respx.post(URL)
        if isinstance(response, Exception):
            route.mock(side_effect=response)
        else:
            route.mock(return_value=response)
        return asyncio.run(go()), route


def ok():
    analysis = Analysis(words=[make_analysis("corriendo", [("corr", "root"), ("iendo", "ending")]), make_analysis("intruder")])
    return httpx.Response(200, json=answer(analysis.model_dump_json()))


def test_the_schema_has_no_references_left():
    text = json.dumps(ANALYSIS_SCHEMA)
    assert "$ref" not in text and "$defs" not in text
    assert ANALYSIS_SCHEMA["properties"]["words"]["items"]["properties"]["parts"]["items"]["properties"]["kind"]["enum"]
    assert inline_schema({"$defs": {"A": {"type": "string"}}, "items": [{"$ref": "#/$defs/A"}]}) == {"items": [{"type": "string"}]}


def test_a_request_sends_the_prompt_schema_and_key_header():
    results, route = run(ok(), thinking_level="low")
    request = route.calls.last.request
    assert request.headers["x-goog-api-key"] == "secret-key" and "secret-key" not in str(request.url)
    body = json.loads(request.content)
    assert "etymologist" in body["systemInstruction"]["parts"][0]["text"]
    assert '<word text="corriendo"' in body["contents"][0]["parts"][0]["text"]
    config = body["generationConfig"]
    assert config["responseMimeType"] == "application/json" and config["responseJsonSchema"] == ANALYSIS_SCHEMA
    assert config["thinkingConfig"] == {"thinkingLevel": "LOW"}
    # Words that weren't asked about are dropped.
    assert list(results) == ["corriendo"] and [p.segment for p in results["corriendo"].parts] == ["corr", "iendo"]


def test_thinking_is_left_to_the_model_by_default_and_thoughts_are_skipped():
    analysis = Analysis(words=[make_analysis("corriendo")]).model_dump_json()
    body = {"candidates": [{"content": {"parts": [{"text": "thinking…", "thought": True}, {"text": analysis}]}, "finishReason": "STOP"}]}
    results, route = run(httpx.Response(200, json=body))
    assert "thinkingConfig" not in json.loads(route.calls.last.request.content)["generationConfig"]
    assert list(results) == ["corriendo"]


@pytest.mark.parametrize(
    ("response", "code"),
    [
        (httpx.Response(429, json={"error": {"code": 429, "message": "Quota exceeded", "status": "RESOURCE_EXHAUSTED"}}), "busy"),
        (httpx.Response(403, json={"error": {"message": "API key not valid"}}), "unavailable"),
        (httpx.Response(503, text="overloaded"), "busy"),
        (httpx.Response(502, text="bad gateway"), "unavailable"),
        (httpx.ConnectError("no route"), "unavailable"),
        (httpx.Response(200, json={"promptFeedback": {"blockReason": "SAFETY"}}), "refused"),
        (httpx.Response(200, json=answer("", "SAFETY")), "refused"),
        (httpx.Response(200, json=answer('{"words": [{"word": "corr', "MAX_TOKENS")), "incomplete"),
        (httpx.Response(200, json=answer('{"words": "nope"}')), "incomplete"),
        (httpx.Response(200, json={"candidates": []}), "incomplete"),
        (httpx.Response(200, text="<html>"), "incomplete"),
        (httpx.Response(200, json=[]), "incomplete"),
        (httpx.Response(200, json={"candidates": ["x"]}), "incomplete"),
        (httpx.Response(400, json=[{"error": {"message": "x"}}]), "unavailable"),
        (httpx.Response(404, json={"error": "gone"}), "unavailable"),
    ],
)
def test_failures_become_etymology_errors(response, code, monkeypatch):
    monkeypatch.setattr(gemini_module, "RETRY_PAUSE", 0)
    with pytest.raises(EtymologyError) as caught:
        run(response)
    assert caught.value.code == code


def test_a_rate_limit_carries_the_wait_google_asks_for():
    details = [{"@type": "type.googleapis.com/google.rpc.RetryInfo", "retryDelay": "37s"}]
    with pytest.raises(EtymologyError) as caught:
        run(httpx.Response(429, json={"error": {"code": 429, "status": "RESOURCE_EXHAUSTED", "details": details}}))
    assert caught.value.code == "busy" and caught.value.retry_after == 37.0


def test_high_demand_is_asked_again_once_then_rests_briefly(monkeypatch):
    monkeypatch.setattr(gemini_module, "RETRY_PAUSE", 0)
    busy = httpx.Response(503, json={"error": {"code": 503, "message": "This model is currently experiencing high demand."}})

    async def go():
        async with httpx.AsyncClient() as http:
            return await GeminiEtymologist(http, "secret-key", "gemini-3.8-flash").analyze(WORDS, "es")

    with respx.mock:
        route = respx.post(URL).mock(side_effect=[busy, ok()])
        assert list(asyncio.run(go())) == ["corriendo"] and route.call_count == 2
    with pytest.raises(EtymologyError) as caught:
        run(busy)
    assert caught.value.code == "busy" and caught.value.retry_after == gemini_module.OVERLOAD_REST
