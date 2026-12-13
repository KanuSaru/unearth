"""The same breakdown as app/etymology.py, written by Google's Gemini instead of Claude.

Gemini's API has a free tier, so this lets the app explain words in prose
while no Claude credits are available. It gets the same system prompt, the
same per-word Wiktionary excerpts and the same JSON schema as Claude, through
the REST endpoint (``models/{model}:generateContent``), so no extra SDK is needed.
"""

import asyncio
import copy
import logging

import httpx
from pydantic import ValidationError

from app.etymology import SYSTEM_PROMPT, Analysis, EtymologyError, UiLang, WordAnalysis, WordRequest, build_prompt, collect

log = logging.getLogger(__name__)

API = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
# finishReason values that mean the answer was withheld rather than cut short.
BLOCKED = {"SAFETY", "BLOCKLIST", "PROHIBITED_CONTENT", "SPII", "RECITATION", "LANGUAGE", "OTHER"}


def inline_schema(schema: dict) -> dict:
    """A JSON schema with every ``$ref`` to ``$defs`` replaced by the definition itself:
    Gemini's structured output documents nested objects, not references."""
    schema = copy.deepcopy(schema)
    defs = schema.pop("$defs", {})

    def resolve(node):
        if isinstance(node, dict):
            ref = node.get("$ref")
            if isinstance(ref, str) and ref.startswith("#/$defs/"):
                return resolve(copy.deepcopy(defs[ref.removeprefix("#/$defs/")]))
            return {k: resolve(v) for k, v in node.items()}
        if isinstance(node, list):
            return [resolve(v) for v in node]
        return node

    return resolve(schema)


ANALYSIS_SCHEMA = inline_schema(Analysis.model_json_schema())


OVERLOADED = {500, 503}  # Google's "high demand" and passing internal errors
RETRY_PAUSE = 2.0  # seconds before asking once more
OVERLOAD_REST = 30.0  # seconds Gemini is skipped after a second overloaded answer

class GeminiEtymologist:
    """Asks Gemini for the breakdown of a list of words; raises EtymologyError like Etymologist."""

    def __init__(
        self, http: httpx.AsyncClient, api_key: str, model: str, thinking_level: str = "default", max_tokens: int = 16000
    ) -> None:
        self._http = http
        self._key = api_key
        self._model = model
        self._thinking_level = thinking_level
        self._max_tokens = max_tokens

    async def analyze(self, words: list[WordRequest], ui: UiLang) -> dict[str, WordAnalysis]:
        """The analysis of each word, keyed by the word as given."""
        config: dict = {
            "responseMimeType": "application/json",
            "responseJsonSchema": ANALYSIS_SCHEMA,
            "maxOutputTokens": self._max_tokens,
        }
        if self._thinking_level and self._thinking_level != "default":
            config["thinkingConfig"] = {"thinkingLevel": self._thinking_level.upper()}
        body = {
            "systemInstruction": {"parts": [{"text": SYSTEM_PROMPT}]},
            "contents": [{"role": "user", "parts": [{"text": build_prompt(words, ui)}]}],
            "generationConfig": config,
        }
        for attempt in range(2):
            try:
                # The key goes in a header, not in the URL, so it never shows up in request logs.
                response = await self._http.post(API.format(model=self._model), json=body, headers={"x-goog-api-key": self._key})
            except httpx.HTTPError as exc:
                log.warning("Gemini unreachable: %s", exc)
                raise EtymologyError("unavailable") from exc
            if response.status_code not in OVERLOADED or attempt:
                break
            log.warning("Gemini overloaded (%s), asking again in %s s", response.status_code, RETRY_PAUSE)
            await asyncio.sleep(RETRY_PAUSE)
        if response.status_code in OVERLOADED:
            # "High demand" passes in seconds or minutes, unlike a bad key: rest briefly.
            log.warning("Gemini overloaded again (%s): %s", response.status_code, _error(response))
            raise EtymologyError("busy", retry_after=OVERLOAD_REST)
        if response.status_code == 429:
            # A per-minute limit (wait a few seconds) or the day's quota (wait till tomorrow);
            # Google says which through the retry delay it sends.
            delay = _retry_delay(response)
            log.warning("Gemini rate limit or free-tier quota reached (retry in %s s): %s", delay, _error(response))
            raise EtymologyError("busy", retry_after=delay)
        if response.status_code == 404:
            log.error("Gemini model %r not found: set GEMINI_MODEL to a current model (%s)", self._model, _error(response))
            raise EtymologyError("unavailable")
        if response.status_code >= 400:
            # 400 (bad request or key), 403 (key not allowed), other 5xx (outage).
            log.error("Gemini API error %s: %s", response.status_code, _error(response))
            raise EtymologyError("unavailable")

        try:
            data = response.json()
        except ValueError as exc:
            log.error("Gemini answered with something other than JSON")
            raise EtymologyError("incomplete") from exc
        if not isinstance(data, dict):
            log.error("Gemini answered with an unexpected JSON value")
            raise EtymologyError("incomplete")
        blocked = _dict(data.get("promptFeedback")).get("blockReason")
        if blocked:
            log.info("Gemini blocked the prompt: %s", blocked)
            raise EtymologyError("refused")
        candidates = data.get("candidates")
        first = _dict(candidates[0]) if isinstance(candidates, list) and candidates else {}
        if not first:
            log.error("Gemini returned no candidate")
            raise EtymologyError("incomplete")
        finish = first.get("finishReason")
        if finish in BLOCKED:
            log.info("Gemini withheld the answer: %s", finish)
            raise EtymologyError("refused")
        if finish == "MAX_TOKENS":
            log.error("Gemini answer cut off at maxOutputTokens")
            raise EtymologyError("incomplete")
        parts = _dict(first.get("content")).get("parts")
        parts = [_dict(p) for p in parts] if isinstance(parts, list) else []
        text = "".join(str(p.get("text", "")) for p in parts if not p.get("thought"))
        try:
            answer = Analysis.model_validate_json(text)
        except ValidationError as exc:
            log.error("Gemini answer did not match the schema: %s", exc.errors()[:3])
            raise EtymologyError("incomplete") from exc
        return collect(answer, words)


def _dict(value) -> dict:
    """``value`` when it is a JSON object, else an empty one: an odd answer must not crash."""
    return value if isinstance(value, dict) else {}


def _error_body(response: httpx.Response) -> dict:
    try:
        return _dict(_dict(response.json()).get("error"))
    except ValueError:
        return {}


def _error(response: httpx.Response) -> str:
    """The error message of a failed call, never more than a line."""
    return str(_error_body(response).get("message") or response.text)[:300]


def _retry_delay(response: httpx.Response) -> float | None:
    """The wait Google asks for in a 429 (a RetryInfo detail such as "37s"), in seconds."""
    details = _error_body(response).get("details")
    for detail in details if isinstance(details, list) else []:
        delay = _dict(detail).get("retryDelay")
        if isinstance(delay, str) and delay.endswith("s"):
            try:
                return float(delay[:-1])
            except ValueError:
                return None
    return None
