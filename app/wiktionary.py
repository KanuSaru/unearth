"""Reading etymologies and definitions from Wiktionary.

Pages are fetched as wikitext through the MediaWiki Action API, up to 50 per
request (``action=query&prop=revisions``), so looking up a whole sentence costs
at most three requests: English Wiktionary for the words, again for the lemmas
of inflected forms, and Spanish Wiktionary for Spanish words. The analysis
without Claude adds up to two more, for the pages of the words' parts. From
each page only the language's etymology and definition lines are kept; Claude,
or ``app.wiktionary_analysis``, reads the templates in them ({{inh|es|la|currere}}).

Wikimedia allows 10 requests a minute to clients identified only by IP, and
200 to those whose User-Agent carries contact details: set
WIKTIONARY_USER_AGENT for a deployment.

Wiktionary text is licensed CC BY-SA 4.0; every result links back to the page.
"""

import asyncio
import logging
import re
from dataclasses import dataclass, field
from urllib.parse import quote

import httpx

from app.cache import TTLCache
from app.text import Lang

log = logging.getLogger(__name__)

EN_SITE = "en.wiktionary.org"
ES_SITE = "es.wiktionary.org"

# Level-2 headings: English Wiktionary writes the language's name, Spanish
# Wiktionary a template such as {{lengua|es}} (older pages: the name).
LANGUAGE_NAMES: dict[str, dict[str, Lang]] = {
    EN_SITE: {"english": "en", "spanish": "es"},
    ES_SITE: {"inglés": "en", "español": "es"},
}
ANCHORS: dict[str, dict[Lang, str]] = {
    EN_SITE: {"en": "English", "es": "Spanish"},
    ES_SITE: {"en": "Inglés", "es": "Español"},
}
LENGUA_RE = re.compile(r"\{\{\s*lengua\s*\|\s*([a-z-]+)", re.I)

ETYMOLOGY_RE = re.compile(r"^(etymology|etimolog)", re.I)
# Part-of-speech headings whose definition lines are kept.
POS_RE: dict[str, re.Pattern[str]] = {
    EN_SITE: re.compile(
        r"^(noun|verb|adjective|adverb|pronoun|preposition|conjunction|interjection|prefix|suffix|interfix|"
        r"infix|circumfix|affix|proper noun|article|determiner|numeral|participle|root|combining form|"
        r"contraction|phrase)\b",
        re.I,
    ),
    ES_SITE: re.compile(
        r"^\W*(sustantivo|verbo|adjetivo|adverbio|pronombre|preposici|conjunci|interjecci|prefijo|sufijo|"
        r"interfijo|infijo|afijo|art[ií]culo|forma|participio|ra[ií]z|elemento compositivo)",
        re.I,
    ),
}
# Definition lines: "# ..." on English Wiktionary, ";1: ..." on Spanish Wiktionary.
DEFINITION_RE = {EN_SITE: re.compile(r"^#(?![:*])\s*"), ES_SITE: re.compile(r"^;\s*\d*\s*")}
MAX_DEFINITIONS = 6

HEADING_RE = re.compile(r"^(={2,6})\s*(.+?)\s*\1\s*$")
REF_RE = re.compile(r"<ref[^>/]*/>|<ref[^>]*>.*?</ref>", re.S | re.I)
COMMENT_RE = re.compile(r"<!--.*?-->", re.S)
CATEGORY_RE = re.compile(r"\[\[(Category|Categoría):[^\]]*\]\]", re.I)
# Inflection templates: {{es-verb form of|correr}}, {{inflection of|es|correr||...}},
# {{plural of|en|cat}}. Other "... of" templates (synonym of, abbreviation of)
# name a different word and are not followed.
FORM_OF_RE = re.compile(
    r"\{\{\s*((?:[a-z]{2,3}-)?(?:(?:verb|adj|noun|adjective|ing|past|third-person singular) )?form of|"
    r"(?:[a-z]{2,3}-)?(?:inflection|plural|gerund|(?:present |past )?participle|(?:simple )?past(?: tense)?|"
    r"third-person singular|(?:feminine|masculine)(?: singular| plural)?|comparative|superlative) of)\s*\|([^{}]*)\}\}"
)
LINK_RE = re.compile(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]")

# Lines in an etymology section that carry no etymology: images and
# maintenance templates. A lone {{root|...}} or {{etimología|...}} is kept.
FILE_PREFIXES = ("[[File:", "[[Image:", "[[Archivo:", "[[Imagen:")
LONE_TEMPLATE_RE = re.compile(r"^\{\{\s*([^|{}]+?)\s*(?:\|[^{}]*)?\}\}$")
SKIP_TEMPLATES = {
    "wp", "wikipedia", "was wotd", "rfe", "rfv-etym", "etymid", "dercat", "picdic", "multiple images",
    "also", "pron-graf", "attention", "checksense", "etystub", "rfi",
}

BATCH = 50  # titles per request, the API's limit for anonymous clients
RETRIES = 2  # extra attempts after a 429 or 503


@dataclass
class Entry:
    """What one Wiktionary page says about a word in one language."""

    site: str
    title: str
    url: str
    text: str  # etymology and definitions, with "## Heading" lines
    has_etymology: bool
    lemma: str | None = None  # the lemma, when the page is an inflected form


@dataclass
class Lookup:
    """The sources found for a word."""

    word: str
    lang: Lang
    lemma: str
    entries: list[Entry] = field(default_factory=list)
    complete: bool = True  # False when a Wiktionary request failed, so "no entry" may be wrong


def page_url(site: str, title: str, anchor: str = "") -> str:
    url = f"https://{site}/wiki/{quote(title.replace(' ', '_'))}"
    return f"{url}#{quote(anchor)}" if anchor else url


def _heading_language(site: str, heading: str) -> Lang | None:
    match = LENGUA_RE.search(heading)
    if match:
        code = match.group(1).lower()
        return code if code in ("en", "es") else None  # type: ignore[return-value]
    return LANGUAGE_NAMES[site].get(heading.strip().lower())


def split_languages(site: str, wikitext: str) -> dict[Lang, list[str]]:
    """The lines of the English and Spanish sections of a page."""
    sections: dict[Lang, list[str]] = {}
    current: Lang | None = None
    for line in wikitext.splitlines():
        match = HEADING_RE.match(line.strip())
        if match and len(match.group(1)) == 2:
            current = _heading_language(site, match.group(2))
            if current:
                sections.setdefault(current, [])
            continue
        if current:
            sections[current].append(line)
    return sections


def page_languages(site: str, wikitext: str) -> set[Lang]:
    """Which of English and Spanish have a section on the page."""
    return set(split_languages(site, wikitext))


def _form_of_lemma(line: str, lang: Lang) -> str | None:
    """The lemma named by a "form of" template on a definition line, if any."""
    match = FORM_OF_RE.search(line)
    if not match:
        return None
    name = match.group(1).strip()
    args = [a.strip() for a in match.group(2).split("|") if "=" not in a]
    if not name.startswith(f"{lang}-") and args:
        args = args[1:]  # generic templates start with the language code
    if not args or not args[0]:
        return None
    return LINK_RE.sub(r"\1", args[0]).strip() or None


def extract_entry(site: str, lines: list[str], lang: Lang, max_chars: int) -> tuple[str, bool, str | None]:
    """The etymology and definition lines of a language section.

    Returns the text, whether it has an etymology, and the lemma of a "form
    of" definition (English Wiktionary only).
    """
    body = CATEGORY_RE.sub("", COMMENT_RE.sub("", REF_RE.sub("", "\n".join(lines))))
    parts: list[str] = []
    kind: str | None = None  # "etym", "pos" or None (skipped section)
    definitions = 0
    has_etymology = False
    lemma = None
    for raw in body.splitlines():
        line = raw.strip()
        if not line:
            continue
        heading = HEADING_RE.match(line)
        if heading:
            title = heading.group(2)
            if ETYMOLOGY_RE.match(title):
                kind = "etym"
            elif POS_RE[site].match(title):
                kind, definitions = "pos", 0
            else:
                kind = None
            if kind:
                parts.append(f"## {title}")
            continue
        if kind == "etym":
            lone = LONE_TEMPLATE_RE.match(line)
            if line.startswith(FILE_PREFIXES) or (lone and lone.group(1).strip().lower() in SKIP_TEMPLATES):
                continue
            parts.append(line)
            has_etymology = True
        elif kind == "pos" and DEFINITION_RE[site].match(line):
            if site == EN_SITE and lemma is None:
                lemma = _form_of_lemma(line, lang)
            if definitions < MAX_DEFINITIONS:
                parts.append(line)
                definitions += 1

    # Drop headings left with nothing under them; [[target|label]] links become their label.
    kept = [p for i, p in enumerate(parts) if not (p.startswith("## ") and (i + 1 == len(parts) or parts[i + 1].startswith("## ")))]
    text = LINK_RE.sub(r"\1", "\n".join(kept))
    if len(text) > max_chars:
        text = text[:max_chars].rsplit(" ", 1)[0] + " […]"
    return text, has_etymology, lemma


def _retry_delay(response: httpx.Response, attempt: int) -> float:
    """Seconds before a retry: Retry-After when short, else a small backoff."""
    try:
        return max(0.5, float(response.headers.get("retry-after", "")))
    except ValueError:
        return 2.0 * (attempt + 1)


class Wiktionary:
    """Async Wiktionary client with an in-memory cache of page wikitext."""

    def __init__(self, http: httpx.AsyncClient, cache: TTLCache, max_chars: int = 4000, max_wait: float = 5.0) -> None:
        self._http = http
        self._cache = cache
        self._max_chars = max_chars
        self._max_wait = max_wait  # longest Retry-After worth waiting for

    async def _query(self, site: str, titles: list[str]) -> dict | None:
        """One ``action=query`` call for the pages' wikitext; None when it fails."""
        params = {
            "action": "query",
            "format": "json",
            "formatversion": "2",
            "prop": "revisions",
            "rvprop": "content",
            "rvslots": "main",
            "redirects": "1",
            "titles": "|".join(titles),
        }
        data = await self._api(site, params)
        return data.get("query", {}) if isinstance(data, dict) else None

    async def search(self, site: str, text: str, limit: int = 8) -> list[str] | None:
        """Page titles close to ``text`` (Wiktionary's fuzzy title search, which forgives
        a typo or two: presidnete → presidente); None when the request fails."""
        cached = self._cache.get(("search", site, text))
        if cached is not None:
            return cached
        params = {"action": "opensearch", "format": "json", "search": text, "profile": "fuzzy", "limit": str(limit), "namespace": "0"}
        data = await self._api(site, params)
        if not isinstance(data, list) or len(data) < 2 or not isinstance(data[1], list):
            return None
        titles = [t for t in data[1] if isinstance(t, str)]
        self._cache.set(("search", site, text), titles)
        return titles

    async def _api(self, site: str, params: dict[str, str]) -> dict | list | None:
        """One MediaWiki API call, retried briefly when throttled; None when it fails."""
        for attempt in range(RETRIES + 1):
            try:
                response = await self._http.get(f"https://{site}/w/api.php", params=params)
                if response.status_code in (429, 503):
                    delay = _retry_delay(response, attempt)
                    if attempt < RETRIES and delay <= self._max_wait:
                        await asyncio.sleep(delay)
                        continue
                    log.warning("Wiktionary %s throttled the request (Retry-After %s)", site, delay)
                    return None
                response.raise_for_status()
                return response.json()
            except (httpx.HTTPError, ValueError) as exc:
                log.warning("Wiktionary request to %s failed: %s", site, exc)
                return None
        return None

    async def pages(self, site: str, titles: list[str]) -> dict[str, str | None]:
        """Each title's wikitext (following redirects), or None for a missing page.

        A title whose request failed is left out, so it isn't cached as missing.
        """
        result: dict[str, str | None] = {}
        todo = []
        for title in dict.fromkeys(titles):
            cached = self._cache.get(("page", site, title))
            if cached is not None:
                result[title] = cached or None  # "" marks a missing page
            else:
                todo.append(title)
        for start in range(0, len(todo), BATCH):
            chunk = todo[start : start + BATCH]
            query = await self._query(site, chunk)
            if query is None:
                continue
            # Map each requested title to the page the API answered with.
            renamed = {t: t for t in chunk}
            for step in query.get("normalized", []) + query.get("redirects", []):
                for asked, current in renamed.items():
                    if current == step["from"]:
                        renamed[asked] = step["to"]
            by_title: dict[str, str] = {}
            missing: set[str] = set()
            for page in query.get("pages", []):
                if page.get("missing") or page.get("invalid"):
                    missing.add(page["title"])
                elif page.get("revisions"):
                    by_title[page["title"]] = page["revisions"][0].get("slots", {}).get("main", {}).get("content", "")
            for asked, final in renamed.items():
                if final in by_title:
                    text = by_title[final]
                elif final in missing:
                    text = ""
                else:
                    continue  # content held back (a "continue" answer): not known to be missing
                self._cache.set(("page", site, asked), text)
                result[asked] = text or None
        return result

    def _entry(self, site: str, title: str, wikitext: str | None, lang: Lang) -> Entry | None:
        if not wikitext:
            return None
        lines = split_languages(site, wikitext).get(lang)
        if lines is None:
            return None
        text, has_etymology, lemma = extract_entry(site, lines, lang, self._max_chars)
        if not text:
            return None
        return Entry(
            site=site,
            title=title,
            url=page_url(site, title, ANCHORS[site][lang]),
            text=text,
            has_etymology=has_etymology,
            lemma=lemma if lemma and lemma != title else None,
        )

    async def entries(self, site: str, wanted: list[tuple[str, Lang]]) -> dict[tuple[str, Lang], Entry | None]:
        """The entry of each (title, language) pair, fetched in as few requests as possible."""
        pages = await self.pages(site, [title for title, _ in wanted])
        return {(title, lang): self._entry(site, title, pages.get(title), lang) for title, lang in wanted}

    async def lookup_many(self, words: list[str], lang: Lang | None, fallback: Lang) -> dict[str, Lookup]:
        """Sources for each word: English Wiktionary, plus Spanish Wiktionary for Spanish words.

        ``lang`` None means "decide per word": the language with an entry on
        English Wiktionary, or ``fallback`` when both (or neither) have one.
        An inflected form without its own etymology is replaced by its lemma.
        """
        en_pages = await self.pages(EN_SITE, words)
        lookups: dict[str, Lookup] = {}
        for word in words:
            word_lang = lang
            if word_lang is None:
                found = page_languages(EN_SITE, en_pages.get(word) or "")
                word_lang = next(iter(found)) if len(found) == 1 else fallback
            lookups[word] = Lookup(word=word, lang=word_lang, lemma=word, complete=word in en_pages)

        main: dict[str, Entry | None] = {w: self._entry(EN_SITE, w, en_pages.get(w), lookups[w].lang) for w in words}
        need_lemma = {w: e.lemma for w, e in main.items() if e and e.lemma and not e.has_etymology}
        if need_lemma:
            lemma_pages = await self.pages(EN_SITE, list(need_lemma.values()))
            for word, lemma in need_lemma.items():
                if lemma not in lemma_pages:
                    lookups[word].complete = False
                entry = self._entry(EN_SITE, lemma, lemma_pages.get(lemma), lookups[word].lang)
                if entry is not None:
                    lookups[word].lemma, main[word] = lemma, entry

        for word, entry in main.items():
            if entry is not None:
                lookups[word].entries.append(entry)

        spanish = [w for w in words if lookups[w].lang == "es"]
        if spanish:
            es_pages = await self.pages(ES_SITE, [lookups[w].lemma for w in spanish])
            for word in spanish:
                lemma = lookups[word].lemma
                if lemma not in es_pages:
                    lookups[word].complete = False
                entry = self._entry(ES_SITE, lemma, es_pages.get(lemma), "es")
                if entry is not None:
                    lookups[word].entries.append(entry)
        return lookups
