"""Etymon's web app: the analysis API and the static page that uses it.

    uvicorn app.main:app --reload
"""

import logging
from contextlib import asynccontextmanager
from dataclasses import replace
from pathlib import Path
from typing import Literal

import anthropic
import httpx
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.cache import TTLCache
from app.config import settings
from app.etymology import Etymologist, EtymologyError, WordAnalysis, WordRequest
from app.rate_limit import check_rate_limit, daily_budget
from app.text import detect_language, tokenize
from app.wiktionary import Lookup, Wiktionary

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
logging.getLogger("httpx").setLevel(logging.WARNING)  # one line per Wiktionary call is noise
log = logging.getLogger("etymon")

STATIC = Path(__file__).parent / "static"


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Opens the HTTP clients once and closes them on shutdown."""
    http = httpx.AsyncClient(
        headers={"User-Agent": settings.wiktionary_user_agent},
        timeout=settings.wiktionary_timeout_seconds,
    )
    key = settings.anthropic_api_key
    claude = anthropic.AsyncAnthropic(api_key=key.get_secret_value()) if key else anthropic.AsyncAnthropic()
    app.state.wiktionary = Wiktionary(
        http, TTLCache(settings.cache_max_entries, settings.cache_ttl_seconds), settings.source_max_chars
    )
    app.state.etymologist = Etymologist(
        claude,
        model=settings.claude_model,
        effort=settings.claude_effort,
        max_tokens=settings.claude_max_tokens,
        fallbacks=settings.claude_fallbacks,
    )
    app.state.results = TTLCache(settings.cache_max_entries, settings.cache_ttl_seconds)
    yield
    await http.aclose()
    await claude.close()


app = FastAPI(title="Etymon", version="0.1.0", lifespan=lifespan, docs_url="/api/docs", redoc_url=None)


class AnalyzeRequest(BaseModel):
    text: str = Field(min_length=1, max_length=1000)  # the real limit (MAX_INPUT_CHARS) is checked below
    lang: Literal["auto", "en", "es"] = "auto"
    ui: Literal["en", "es"] = "es"


class Source(BaseModel):
    site: str
    title: str
    url: str


class WordResult(WordAnalysis):
    language: Literal["en", "es"]
    sources: list[Source]


class TokenOut(BaseModel):
    text: str
    analyzed: bool
    key: str


class AnalyzeResponse(BaseModel):
    text: str
    language: Literal["en", "es"] | None
    tokens: list[TokenOut]
    words: dict[str, WordResult]
    truncated: bool  # more words than max_words: the rest were not analysed
    max_words: int
    missing: list[str]  # analysed words Claude gave no answer for


def _result(analysis: WordAnalysis, lookup: Lookup) -> WordResult:
    sources = [Source(site=e.site, title=e.title, url=e.url) for e in lookup.entries]
    data = analysis.model_dump()
    if not sources:
        data["sourced"] = False  # nothing from Wiktionary backs it, whatever the model said
    return WordResult(**data, language=lookup.lang, sources=sources)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/api/analyze", response_model=AnalyzeResponse, dependencies=[Depends(check_rate_limit)])
async def analyze(body: AnalyzeRequest, request: Request) -> AnalyzeResponse:
    """Breaks each content word of the text into its etymological parts."""
    text = body.text.strip()
    if not text:
        raise HTTPException(422, "empty")
    if len(text) > settings.max_input_chars:
        raise HTTPException(422, "too_long")

    lang = None if body.lang == "auto" else body.lang
    lang = lang or detect_language(text)
    tokens = tokenize(text, lang)
    keys = list(dict.fromkeys(t.key for t in tokens if t.analyzed))
    if not keys:
        raise HTTPException(422, "no_words")
    truncated = len(keys) > settings.max_words
    keys = keys[: settings.max_words]
    tokens = [t if t.key in keys else replace(t, analyzed=False) for t in tokens]

    wiktionary: Wiktionary = request.app.state.wiktionary
    etymologist: Etymologist = request.app.state.etymologist
    results: TTLCache = request.app.state.results

    lookups = await wiktionary.lookup_many(keys, lang, fallback=body.ui)
    words: dict[str, WordResult] = {}
    pending: list[WordRequest] = []
    for key in keys:
        lookup = lookups[key]
        cached = results.get((key, lookup.lang, body.ui))
        if cached is not None:
            words[key] = cached
        else:
            pending.append(WordRequest(word=key, lang=lookup.lang, lemma=lookup.lemma, entries=lookup.entries))

    if pending:
        if not daily_budget.take(settings.daily_llm_calls):
            raise HTTPException(503, "daily_limit")
        try:
            analyses = await etymologist.analyze(pending, body.ui)
        except EtymologyError as exc:
            raise HTTPException(503 if exc.code in ("busy", "unavailable") else 502, exc.code) from exc
        for item in pending:
            analysis = analyses.get(item.word)
            if analysis is None:
                continue
            result = _result(analysis, lookups[item.word])
            words[item.word] = result
            # Non-words are cached too (so junk input can't cost a call each time),
            # but not an analysis made while Wiktionary was failing.
            if lookups[item.word].complete:
                results.set((item.word, item.lang, body.ui), result)

    languages = {lookups[k].lang for k in keys}
    return AnalyzeResponse(
        text=text,
        language=lang or (languages.pop() if len(languages) == 1 else None),
        tokens=[TokenOut(text=t.text, analyzed=t.analyzed, key=t.key) for t in tokens],
        words=words,
        truncated=truncated,
        max_words=settings.max_words,
        missing=[k for k in keys if k not in words],
    )


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
