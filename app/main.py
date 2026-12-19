"""Unearth's web app: the analysis API and the static page that uses it.

    uvicorn app.main:app --reload
"""

import asyncio
import logging
import time
from urllib.parse import quote, urlencode
from contextlib import asynccontextmanager
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Literal

import anthropic
import httpx
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, PlainTextResponse, RedirectResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, ValidationError

from app import card, og, seo
from app.cache import TTLCache
from app.store import PostgresStore, Store
from app.config import settings
from app.etymology import Etymologist, EtymologyError, WordAnalysis, WordRequest
from app.gemini import GeminiEtymologist
from app.rate_limit import check_rate_limit, daily_budget
from app.spelling import Speller
from app.text import Lang, detect_language, tokenize
from app.wiktionary import Lookup, Wiktionary
from app.wiktionary_analysis import WiktionaryAnalyst

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
logging.getLogger("httpx").setLevel(logging.WARNING)  # one line per Wiktionary call is noise
log = logging.getLogger("unearth")

STATIC = Path(__file__).parent / "static"

Engine = Literal["claude", "gemini", "wiktionary"]
Model = Literal["claude", "gemini"]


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
    app.state.analyst = WiktionaryAnalyst(app.state.wiktionary)
    app.state.speller = Speller(app.state.wiktionary)
    gemini_key = settings.gemini_api_key
    gemini_http = httpx.AsyncClient(timeout=settings.gemini_timeout_seconds) if gemini_key else None
    app.state.gemini = (
        GeminiEtymologist(
            gemini_http,
            gemini_key.get_secret_value(),
            model=settings.gemini_model,
            thinking_level=settings.gemini_thinking_level,
            max_tokens=settings.gemini_max_tokens,
        )
        if gemini_http
        else None
    )
    # auto mode: a model that failed (no credits, an outage) is skipped until then.
    app.state.paused_until = {"claude": 0.0, "gemini": 0.0}
    app.state.results = TTLCache(settings.cache_max_entries, settings.cache_ttl_seconds)
    app.state.store = None
    if settings.database_url:
        try:
            async with asyncio.timeout(20):  # a database that stalls must not keep the app from starting
                app.state.store = await PostgresStore.connect(settings.database_url.get_secret_value(), settings.store_ttl_days)
        except Exception:
            log.error("Card store unavailable; cards are kept in memory only", exc_info=True)
    log.info(
        "Analyzer: %s (Gemini %s), card store %s",
        settings.analyzer, settings.gemini_model if gemini_http else "off", "on" if app.state.store else "off",
    )
    yield
    if WRITES:
        await asyncio.wait(WRITES, timeout=5)  # cards still being stored
    if app.state.store:
        await app.state.store.close()
    await http.aclose()
    await claude.close()
    if gemini_http:
        await gemini_http.aclose()


app = FastAPI(title="Unearth", version="0.1.0", lifespan=lifespan, docs_url="/api/docs", redoc_url=None)


class AnalyzeRequest(BaseModel):
    text: str = Field(min_length=1, max_length=1000)  # the real limit (MAX_INPUT_CHARS) is checked below
    lang: Literal["auto", "en", "es"] = "auto"
    ui: Literal["en", "es"] = "es"
    # Answer as JSON lines: first the cards read from Wiktionary alone (a second or
    # two), then the model's (tens of seconds) — when a model will be asked.
    stream: bool = False
    # Analyse the words as typed, without correcting them: a coinage or a slang word
    # Wiktionary lacks may sit one letter away from a real word (unsadden, unsaddle).
    exact: bool = False


class Source(BaseModel):
    site: str
    title: str
    url: str


class Suggestion(BaseModel):
    word: str
    language: Literal["en", "es"]


class WordResult(WordAnalysis):
    language: Literal["en", "es"]
    sources: list[Source]
    engine: Engine  # who wrote the breakdown: Claude, Gemini, or the Wiktionary templates alone
    corrected_from: str | None = None  # the word as typed, when it was misspelt and corrected
    suggestion: Suggestion | None = None  # a likelier word in the reader's language (arbol -> árbol)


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
    corrections: dict[str, str] = {}  # misspelt word as typed -> the word analysed instead
    final: bool = True  # False: a quick Wiktionary-only answer; the model's follows (stream mode)


def _result(analysis: WordAnalysis, lookup: Lookup, engine: Engine) -> WordResult:
    sources = [Source(site=e.site, title=e.title, url=e.url) for e in lookup.entries]
    data = analysis.model_dump()
    if not sources:
        data["sourced"] = False  # nothing from Wiktionary backs it, whatever the model said
    return WordResult(**data, language=lookup.lang, sources=sources, engine=engine)


async def _analyze_pending(
    app: FastAPI, pending: list[WordRequest], ui: Literal["en", "es"]
) -> dict[str, tuple[WordAnalysis, Engine]]:
    """Each word's analysis and who wrote it.

    ANALYZER=claude or gemini: that model, its errors reported to the user.
    ANALYZER=auto: Claude, then Gemini (when it has a key), then the Wiktionary
    templates alone. A failure that will likely repeat (no credentials or
    credits, an outage, a used-up quota) skips that model for
    CLAUDE_RETRY_SECONDS, so users don't wait for a call that will fail.
    Words a model leaves out of its answer are filled from Wiktionary.
    """
    mode = settings.analyzer
    analyst: WiktionaryAnalyst = app.state.analyst

    async def from_wiktionary(words: list[WordRequest]) -> dict[str, tuple[WordAnalysis, Engine]]:
        return {k: (a, "wiktionary") for k, a in (await analyst.analyze(words, ui)).items()}

    strict = mode in ("claude", "gemini")
    if mode == "gemini" and app.state.gemini is None:
        log.error("ANALYZER=gemini but GEMINI_API_KEY is not set")
        raise HTTPException(503, "unavailable")
    candidates: list[tuple[Model, Etymologist | GeminiEtymologist]] = []
    if mode in ("auto", "claude"):
        candidates.append(("claude", app.state.etymologist))
    if mode in ("auto", "gemini") and app.state.gemini is not None:
        candidates.append(("gemini", app.state.gemini))
    now = time.monotonic()
    models = [(name, model) for name, model in candidates if strict or now >= app.state.paused_until[name]]
    if not models:
        return await from_wiktionary(pending)
    if not daily_budget.take(settings.daily_llm_calls):
        if strict:
            raise HTTPException(503, "daily_limit")
        return await from_wiktionary(pending)

    for name, model in models:
        try:
            analyses = await model.analyze(pending, ui)
        except EtymologyError as exc:
            if strict:
                raise HTTPException(503 if exc.code in ("busy", "unavailable") else 502, exc.code) from exc
            if exc.code in ("busy", "unavailable"):
                # A rate limit passes soon (the wait the provider gave, else a minute);
                # no credits or an outage, not before CLAUDE_RETRY_SECONDS.
                pause = settings.claude_retry_seconds
                if exc.code == "busy":
                    pause = min(pause, exc.retry_after if exc.retry_after is not None else 60)
                app.state.paused_until[name] = time.monotonic() + pause
                log.warning("%s unavailable (%s): skipped for %d s", name, exc.code, pause)
            continue
        out: dict[str, tuple[WordAnalysis, Engine]] = {k: (a, name) for k, a in analyses.items()}
        omitted = [p for p in pending if p.word not in analyses]
        if omitted and not strict:
            out.update(await from_wiktionary(omitted))
        return out
    return await from_wiktionary(pending)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


RUNNING: set[asyncio.Task] = set()  # model calls still running for streamed answers (kept from garbage collection)
WRITES: set[asyncio.Task] = set()  # cards being written to the store


@dataclass
class Prepared:
    """A request read and looked up, ready for analysis: what both answers share."""

    text: str
    lang: Lang | None
    ui: Literal["en", "es"]
    tokens: list
    keys: list[str]
    truncated: bool
    lookups: dict[str, Lookup]
    corrections: dict[str, str]
    typed_as: dict[str, list[str]]
    suggestions: dict[str, Suggestion]
    words: dict[str, WordResult]  # from the cache
    pending: list[WordRequest]  # still to analyse


async def _prepare(body: AnalyzeRequest, request: Request) -> Prepared:
    """Splits the text, finds the words on Wiktionary, corrects misspellings and takes
    what the cache already has. Input errors are raised here, before any answer starts."""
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
    results: TTLCache = request.app.state.results

    lookups = await wiktionary.lookup_many(keys, lang, fallback=body.ui)

    # Misspelt words (accion, presidnete) are analysed as the word meant (acción,
    # presidente); a real word of the other language (arbol) only gets a suggestion.
    speller: Speller = request.app.state.speller
    capitalised = [t.key for i, t in enumerate(tokens) if t.analyzed and i > 0 and t.text[:1].isupper()]
    names = frozenset(capitalised) - {t.key for t in tokens if not t.text[:1].isupper()}
    found = {} if body.exact else await speller.correct(lookups, lang, body.ui, names)
    suggestions = {typed: Suggestion(word=c.word, language=c.lang) for typed, c in found.items() if not c.sure}
    found = {typed: c for typed, c in found.items() if c.sure}
    corrections = {typed: c.word for typed, c in found.items()}
    for word_lang in {c.lang for c in found.values()}:
        fixed = [c.word for c in found.values() if c.lang == word_lang]
        lookups.update(await wiktionary.lookup_many(fixed, word_lang, fallback=body.ui))
    # The forms typed for each corrected word, unless it was also typed right.
    typed_as: dict[str, list[str]] = {}
    for typed, fixed in corrections.items():
        if fixed not in keys:
            typed_as.setdefault(fixed, []).append(typed)
    if corrections:
        keys = list(dict.fromkeys(corrections.get(k, k) for k in keys))
        tokens = [replace(t, key=corrections[t.key]) if t.key in corrections else t for t in tokens]
    words: dict[str, WordResult] = {}
    for key in keys:
        cached = results.get((key, lookups[key].lang, body.ui))
        if cached is not None:
            words[key] = cached
    # What memory lacks may be in the store, from before a restart: one query.
    store: Store | None = request.app.state.store
    if store and len(words) < len(keys):
        wanted = [(k, lookups[k].lang, body.ui) for k in keys if k not in words]
        for (key, word_lang, ui), card in (await store.get_many(wanted)).items():
            try:
                result = WordResult.model_validate(card)
            except ValidationError:
                continue  # a card from an older shape: analysed again
            results.set((key, word_lang, ui), result)
            words[key] = result
    pending = [
        WordRequest(word=k, lang=lookups[k].lang, lemma=lookups[k].lemma, entries=lookups[k].entries) for k in keys if k not in words
    ]
    return Prepared(text, lang, body.ui, tokens, keys, truncated, lookups, corrections, typed_as, suggestions, words, pending)


def _add(app: FastAPI, ready: Prepared, analyses: dict[str, tuple[WordAnalysis, Engine]], cache: bool) -> dict[str, WordResult]:
    """The cached cards plus the new analyses as cards; ``cache`` keeps the models' ones."""
    words = dict(ready.words)
    results: TTLCache = app.state.results
    for item in ready.pending:
        if item.word not in analyses:
            continue
        analysis, engine = analyses[item.word]
        result = _result(analysis, ready.lookups[item.word], engine)
        words[item.word] = result
        # A model's answers (Claude's or Gemini's) are cached, non-words too (so
        # junk input can't cost a call each time), but not one made while
        # Wiktionary was failing. Wiktionary-only answers are cheap to rebuild
        # from the cached pages and are not kept, so a model takes over as soon
        # as one answers again.
        if cache and engine != "wiktionary" and ready.lookups[item.word].complete:
            results.set((item.word, item.lang, ready.ui), result)
            _store(app, (item.word, item.lang, ready.ui), engine, result)
    return words


def _store(app: FastAPI, key: tuple[str, str, str], engine: Engine, result: WordResult) -> None:
    """Writes a card to the store in the background: the answer doesn't wait for it."""
    store: Store | None = app.state.store
    if not store:
        return
    card = result.model_dump(mode="json", exclude={"corrected_from", "suggestion"})
    task = asyncio.ensure_future(store.put(key, engine, card))
    WRITES.add(task)
    task.add_done_callback(WRITES.discard)


def _response(ready: Prepared, words: dict[str, WordResult], final: bool = True) -> AnalyzeResponse:
    languages = {ready.lookups[k].lang for k in ready.keys}
    return AnalyzeResponse(
        text=ready.text,
        language=ready.lang or (languages.pop() if len(languages) == 1 else None),
        tokens=[TokenOut(text=t.text, analyzed=t.analyzed, key=t.key) for t in ready.tokens],
        # The correction is added on the way out, not cached: the same card answers
        # whoever types the word right.
        words={
            k: r.model_copy(
                update={"corrected_from": ", ".join(ready.typed_as[k]) if k in ready.typed_as else None, "suggestion": ready.suggestions.get(k)}
            )
            for k, r in words.items()
        },
        corrections=ready.corrections,
        truncated=ready.truncated,
        max_words=settings.max_words,
        missing=[k for k in ready.keys if k not in words],
        final=final,
    )


def _model_will_be_asked(app: FastAPI) -> bool:
    """Auto mode with a model not resting: the answer will take a while."""
    if settings.analyzer != "auto":
        return False
    now = time.monotonic()
    available = {"claude": True, "gemini": app.state.gemini is not None}
    return any(available[name] and now >= until for name, until in app.state.paused_until.items())


@app.post("/api/analyze", response_model=AnalyzeResponse, dependencies=[Depends(check_rate_limit)])
async def analyze(body: AnalyzeRequest, request: Request):
    """Breaks each content word of the text into its etymological parts.

    With ``stream``, the answer is JSON lines: a quick Wiktionary-only answer
    (``final: false``) when a model will be asked, then the final one.
    """
    app = request.app
    ready = await _prepare(body, request)
    if not body.stream or not ready.pending or not _model_will_be_asked(app):
        words = _add(app, ready, await _analyze_pending(app, ready.pending, body.ui), cache=True) if ready.pending else ready.words
        response = _response(ready, words)
        if not body.stream:
            return response
        return StreamingResponse(iter([response.model_dump_json() + "\n"]), media_type="application/x-ndjson")

    analyst: WiktionaryAnalyst = app.state.analyst

    async def finish() -> dict[str, WordResult]:
        return _add(app, ready, await _analyze_pending(app, ready.pending, body.ui), cache=True)

    # The model starts at once, alongside the quick answer, and runs to the end
    # even if the reader leaves: the call is paid for, so its answer is cached.
    model = asyncio.ensure_future(finish())
    RUNNING.add(model)
    model.add_done_callback(RUNNING.discard)

    async def lines():
        quick: dict[str, WordResult] | None = None
        try:
            found = await analyst.analyze(ready.pending, body.ui)
            quick = _add(app, ready, {k: (a, "wiktionary") for k, a in found.items()}, cache=False)
            yield _response(ready, quick, final=False).model_dump_json() + "\n"
        except Exception:
            log.exception("Wiktionary-only analysis failed; waiting for the model")
        try:
            words = await asyncio.shield(model)
        except Exception:
            log.exception("Analysis failed after the answer had started")
            words = quick if quick is not None else ready.words
        yield _response(ready, words).model_dump_json() + "\n"

    # No buffering on the way (proxies), so the first line shows at once.
    return StreamingResponse(lines(), media_type="application/x-ndjson", headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"})


def _base() -> str:
    return settings.public_url.rstrip("/")


def _html(content: str, cache: bool = True) -> HTMLResponse:
    return HTMLResponse(content, headers={"Cache-Control": "public, max-age=300" if cache else "no-store"})


def _reader(request: Request) -> Literal["en", "es"]:
    """The page's language, from its address: /es/… is Spanish, the rest English."""
    return "es" if request.url.path == "/es" or request.url.path.startswith("/es/") else "en"


def _moved(request: Request, ui: str | None) -> RedirectResponse | None:
    """The older ?ui=es and ?ui=en addresses, moved for good to /es/… and /…."""
    if ui not in ("es", "en"):
        return None
    rest = urlencode([(k, v) for k, v in request.query_params.multi_items() if k != "ui"])
    path = request.scope["raw_path"].decode("latin-1")  # still escaped: "what%3F" keeps its ?
    return RedirectResponse(("/es" if ui == "es" else "") + path + (f"?{rest}" if rest else ""), status_code=301)


@app.get("/", include_in_schema=False)
@app.get("/es/", include_in_schema=False)
@app.get("/es", include_in_schema=False)
def index(request: Request, ui: str | None = None) -> Response:
    if request.url.path == "/" and (moved := _moved(request, ui)):
        return moved
    return _html(seo.page(_base(), _reader(request), "/"))


PRERENDER = asyncio.Semaphore(2)  # word pages built at once for crawlers: each may read Wiktionary
PRERENDER_SECONDS = 3.0  # the page waits this long at most for its summary


async def _summary_words(
    request: Request, query: str, lang: str | None, ui: Literal["en", "es"], exact: bool = False, wait: bool = False
) -> list[WordResult] | None:
    """The words of a /w/ address as cards, from the cache or Wiktionary alone (no model
    call), for the page's plain-HTML summary: [] when the text has no words, None when
    they couldn't be had in time (two pages already being built, a slow Wiktionary).
    The page is served then without the summary; the script fills it in either way.
    ``wait``: a reader's own request (a download) queues for a slot, a little longer."""
    if PRERENDER.locked() and not wait:
        return None  # no queue: a burst of word pages never holds the others back
    try:
        async with asyncio.timeout(PRERENDER_SECONDS * (4 if wait else 1)), PRERENDER:
            body = AnalyzeRequest(text=query[:1000], lang=lang if lang in ("es", "en") else "auto", ui=ui, exact=exact)
            ready = await _prepare(body, request)
            analyses = {}
            if ready.pending:
                found = await request.app.state.analyst.analyze(ready.pending, ui)
                analyses = {k: (a, "wiktionary") for k, a in found.items()}
            answer = _response(ready, _add(request.app, ready, analyses, cache=False))
            return [answer.words[k] for k in ready.keys if k in answer.words]
    except HTTPException:
        return []  # empty, too long, no words
    except TimeoutError:
        return None
    except Exception:
        log.warning("No summary for /w/%s", query, exc_info=True)
        return None


@app.get("/w/", include_in_schema=False)
@app.get("/w", include_in_schema=False)
@app.get("/es/w/", include_in_schema=False)
@app.get("/es/w", include_in_schema=False)
def search_form(request: Request, q: str = "") -> Response:
    """The search form without the script: /w/?q=árbol becomes /w/árbol (/es/w/árbol in Spanish)."""
    q, root = q.strip(), "/es" if _reader(request) == "es" else ""
    return RedirectResponse(f"{root}/w/{quote(q)}" if q else f"{root}/", status_code=303)


@app.get("/w/{query:path}", include_in_schema=False)
@app.get("/es/w/{query:path}", include_in_schema=False)
async def word_page(
    query: str, request: Request, ui: str | None = None, lang: str | None = None, exact: str | None = None
) -> Response:
    """/w/árbol or /w/el presidente: the page for those words, which the script analyses.

    Meant for launchers (Raycast, Alfred, ueli), browser keyword searches and
    shared links: https://unearth.erickdonado.com/w/{query}. Served with a plain
    summary of each word for crawlers that don't run scripts.
    """
    if _reader(request) == "en" and (moved := _moved(request, ui)):
        return moved
    query = query.replace("+", " ").strip()  # some launchers send spaces as +
    reader = _reader(request)
    words = await _summary_words(request, query, lang, reader, exact == "1") if query else []
    word_lang = lang if lang in ("es", "en") else None
    page = seo.page(_base(), reader, f"/w/{quote(query)}", query=query, word_lang=word_lang, words=words, exact=exact == "1")
    return _html(page, cache=words is not None)


PICTURES: TTLCache[bytes] = TTLCache(100, 86400)  # drawn previews and cards, ~60-250 KB each
DRAWING = asyncio.Semaphore(1)  # one Pillow drawing at a time: the cached fonts are shared, FreeType isn't thread-safe


async def _picture(
    request: Request, query: str, ui: str | None, lang: str | None, exact: str | None, kind: str, shape: str = "landscape"
) -> Response | None:
    """The PNG ``kind`` ("og" or "card", in ``shape``) of the first word of /w/{query}, or None when there
    is none: no such word (``request.state.settled``) or none to be had for now."""
    query = query.replace("+", " ").strip()
    reader = "es" if ui == "es" else "en"
    words = await _summary_words(request, query, lang if lang in ("es", "en") else None, reader, exact == "1", wait=kind == "card") if query else []
    known = [w for w in words or [] if w.is_word and (w.definition or w.parts)]
    # Only a real "not a word" is settled; busy, slow or an empty card is a lookup that failed for now.
    request.state.settled = words is not None and all(not w.is_word for w in words)
    if not known:
        return None
    word = known[0]
    key = (kind, shape, word.word, word.language, word.engine, reader)  # the engine: a model's card replaces Wiktionary's
    if (png := PICTURES.get(key)) is None:
        async with DRAWING:
            png = await asyncio.to_thread(og.render, word, reader) if kind == "og" else await asyncio.to_thread(card.render, word, reader, shape)
        PICTURES.set(key, png)
    # A download asks again each time: the model's card may have replaced the quick one since.
    return Response(png, media_type="image/png", headers={"Cache-Control": "public, max-age=86400" if kind == "og" else "no-cache"})


@app.api_route("/og/{query:path}", methods=["GET", "HEAD"], include_in_schema=False)
async def og_image(query: str, request: Request, ui: str | None = None, lang: str | None = None, exact: str | None = None) -> Response:
    """The link preview of /w/{query}: its first word cut into its parts. Falls back to the
    site's picture when the word isn't one, or for now when it can't be had in time."""
    if (picture := await _picture(request, query, ui, lang, exact, "og")) is not None:
        return picture
    fallback = f'/static/{"og.png" if ui == "es" else "og-en.png"}'
    return RedirectResponse(fallback, status_code=302, headers={"Cache-Control": "public, max-age=86400" if request.state.settled else "no-store"})


@app.api_route("/card/{query:path}", methods=["GET", "HEAD"], include_in_schema=False)
async def card_image(
    query: str, request: Request, ui: str | None = None, lang: str | None = None, exact: str | None = None, shape: str | None = None
) -> Response:
    """A picture of the card of /w/{query}'s first word, for the Download image button:
    1920x1080, or 1080x1920 with ?shape=portrait."""
    shape = "portrait" if shape == "portrait" else "landscape"
    if (picture := await _picture(request, query, ui, lang, exact, "card", shape)) is not None:
        return picture
    if request.state.settled:
        return PlainTextResponse("No such word", status_code=404)
    return PlainTextResponse("Try again in a moment", status_code=503, headers={"Retry-After": "5", "Cache-Control": "no-store"})


@app.get("/robots.txt", include_in_schema=False)
def robots() -> PlainTextResponse:
    return PlainTextResponse(seo.robots(_base()))


@app.get("/sitemap.xml", include_in_schema=False)
def sitemap() -> Response:
    return Response(seo.sitemap(_base()), media_type="application/xml")


@app.get("/llms.txt", include_in_schema=False)
def llms() -> PlainTextResponse:
    return PlainTextResponse(seo.llms(_base()), media_type="text/markdown; charset=utf-8")


@app.get("/opensearch.xml", include_in_schema=False)
def opensearch() -> Response:
    return Response(seo.opensearch(_base()), media_type="application/opensearchdescription+xml")


@app.get("/manifest.webmanifest", include_in_schema=False)
def manifest() -> JSONResponse:
    return JSONResponse(seo.manifest(_base()), media_type="application/manifest+json")


@app.get("/favicon.ico", include_in_schema=False)
def favicon() -> FileResponse:
    return FileResponse(STATIC / "favicon.ico", media_type="image/x-icon", headers={"Cache-Control": "public, max-age=86400"})


app.mount("/static", StaticFiles(directory=STATIC), name="static")
