"""What crawlers and link previews read: the server-written page and the crawler files."""

import asyncio
import json
import re
from pathlib import Path

import pytest

from app import main, seo
from app.config import settings
from tests.test_api import client  # noqa: F401  (the fixture, with Wiktionary mocked)


def jsonld(html: str) -> dict:
    return json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', html).group(1))


def test_the_address_decides_the_language(client):
    es = client.get("/es/", headers={"accept-language": "en"}).text
    en = client.get("/", headers={"accept-language": "es-CO,es;q=0.9"}).text
    assert '<html lang="es">' in es and "Desentierra" in es and "{{" not in es
    assert 'href="/es/w/biodegradable"' in es and 'action="/es/w/"' in es
    assert '<html lang="en">' in en and "Unearth what words mean" in en and "{{" not in en
    assert 'href="/w/biodegradable"' in en and "Vary" not in client.get("/").headers
    assert '<html lang="es">' in client.get("/es").text
    assert '<html lang="es">' in client.get("/es/w/president").text


def test_the_older_ui_addresses_move_for_good(client):
    moved = client.get("/w/presidente?lang=es&ui=es&exact=1", follow_redirects=False)
    assert moved.status_code == 301 and moved.headers["location"] == "/es/w/presidente?lang=es&exact=1"
    assert client.get("/?ui=en", follow_redirects=False).headers["location"] == "/"
    assert client.get("/?ui=es", follow_redirects=False).headers["location"] == "/es/"
    for typed in ("%C3%A1rbol", "what%3F", "C%23", "100%25"):  # escapes survive the move
        assert client.get(f"/w/{typed}?ui=es", follow_redirects=False).headers["location"] == f"/es/w/{typed}"
    assert client.get("/es/w/?q=árbol", follow_redirects=False).headers["location"] == "/es/w/%C3%A1rbol"


def test_the_landing_page_shows_the_name_as_a_tree(client):
    page = client.get("/").text
    assert re.search(r'<h1 class="word"[^>]*><span class="seg"[^>]*>un</span><span class="seg"[^>]*>earth</span></h1>', page)
    assert "eorþe" in page and "take out of the earth" in page


def test_head_tags(client):
    page = client.get("/").text
    base = settings.public_url
    assert f'<link rel="canonical" href="{base}/">' in page
    assert f'<link rel="alternate" hreflang="es" href="{base}/es/">' in page
    assert f'<link rel="alternate" hreflang="x-default" href="{base}/">' in page
    spanish = client.get("/es/w/president").text
    assert f'<link rel="canonical" href="{base}/es/w/president">' in spanish
    assert f'<link rel="alternate" hreflang="en" href="{base}/w/president">' in spanish
    assert f'<meta property="og:image" content="{base}/static/og-en.png">' in page
    assert 'name="twitter:card" content="summary_large_image"' in page
    data = jsonld(page)
    site = next(n for n in data["@graph"] if n["@type"] == "WebSite")
    assert site["potentialAction"]["target"]["urlTemplate"] == f"{base}/w/{{search_term_string}}"


def test_a_word_page_carries_its_breakdown_without_the_script(client, monkeypatch):
    monkeypatch.setattr(settings, "analyzer", "auto")
    page = client.get("/w/president")
    assert page.status_code == 200
    html = page.text
    assert "<title>president: etymology and meaning | Unearth</title>" in html
    assert '<article class="card prerender" lang="en">' in html and "<h2>president</h2>" in html
    assert "Wiktionary" in html and 'class="intro"' not in html
    assert f'<link rel="canonical" href="{settings.public_url}/w/president">' in html
    term = jsonld(html)["@graph"][0]
    assert term["@type"] == "DefinedTerm" and term["name"] == "president"
    assert f'<meta property="og:image" content="{settings.public_url}/og/president?ui=en">' in html


def test_a_word_page_shares_a_picture_of_its_word(client, monkeypatch):
    from io import BytesIO

    from PIL import Image

    monkeypatch.setattr(settings, "analyzer", "auto")
    monkeypatch.setattr(main, "PICTURES", main.TTLCache(10, 60))
    image = client.get("/og/president?ui=en")
    assert image.headers["content-type"] == "image/png" and client.messages.calls == []
    assert Image.open(BytesIO(image.content)).size == (1200, 630)
    assert client.head("/og/president?ui=en").status_code == 200
    card = client.get("/card/president?ui=en")  # the Download image button's picture, a different drawing
    assert card.headers["content-type"] == "image/png" and card.content != image.content
    assert Image.open(BytesIO(card.content)).size == (1920, 1080)
    assert Image.open(BytesIO(client.get("/card/president?ui=en&shape=portrait").content)).size == (1080, 1920)
    assert client.get("/card/xqzzt?ui=es").status_code == 503  # an empty card: maybe a failed lookup, try again
    missing = client.get("/og/xqzzt?ui=es", follow_redirects=False)
    assert missing.status_code == 302 and missing.headers["location"] == "/static/og.png"
    assert missing.headers["cache-control"] == "no-store"  # an empty card can't tell "no page" from a failed lookup


def test_a_settled_non_word_gets_no_picture(client, monkeypatch):
    from tests.conftest import make_analysis

    monkeypatch.setattr(settings, "analyzer", "auto")
    monkeypatch.setattr(main, "PICTURES", main.TTLCache(10, 60))
    client.messages.analyses["qzxa"] = make_analysis("qzxa", is_word=False, parts=[])
    client.post("/api/analyze", json={"text": "qzxa", "lang": "en", "ui": "en"})  # the model's card says: not a word
    assert client.get("/card/qzxa?lang=en&ui=en").status_code == 404
    preview = client.get("/og/qzxa?lang=en&ui=en", follow_redirects=False)
    assert preview.status_code == 302 and preview.headers["cache-control"] == "public, max-age=86400"


def test_a_download_waits_for_a_slot(client, monkeypatch):
    monkeypatch.setattr(settings, "analyzer", "auto")
    monkeypatch.setattr(main, "PICTURES", main.TTLCache(10, 60))
    monkeypatch.setattr(main, "PRERENDER", asyncio.Semaphore(1))
    assert client.get("/card/president?ui=en").headers["cache-control"] == "no-cache"


def test_a_busy_or_failed_lookup_shares_the_site_picture_for_now(client, monkeypatch):
    monkeypatch.setattr(main, "PICTURES", main.TTLCache(10, 60))
    monkeypatch.setattr(main, "PRERENDER", asyncio.Semaphore(0))  # two pages already being built
    busy = client.get("/og/president?ui=en", follow_redirects=False)
    assert busy.status_code == 302 and busy.headers["cache-control"] == "no-store"


def test_the_share_picture_keeps_exact(client, monkeypatch):
    from tests import wikitext as wt
    from tests.test_api import PAGES

    monkeypatch.setitem(PAGES, "presidente", wt.PRESIDENTE_EN)
    page = client.get("/es/w/presidente?lang=es&exact=1").text
    assert f'content="{settings.public_url}/og/presidente?lang=es&amp;ui=es&amp;exact=1"' in page


def test_the_share_picture_draws_parts_and_intermediate_forms():
    from io import BytesIO

    from PIL import Image

    from app import card, og
    from app.etymology import Combination
    from tests.conftest import make_analysis

    word = make_analysis("biodegradable", [("bio", "combining_form"), ("de", "prefix"), ("grad", "root"), ("able", "suffix")],
                         combinations=[Combination(first=2, last=3, form="gradable", meaning=""), Combination(first=1, last=3, form="degradable", meaning="")])
    many = make_analysis("x" * 16, [(c * 2, "root") for c in "abcdefgh"], explanation="", history=[])
    deep = make_analysis("abcd", [("a", "prefix"), ("b", "prefix"), ("c", "root"), ("d", "suffix")], combinations=[
        Combination(first=2, last=3, form="cd", meaning=""), Combination(first=1, last=3, form="bcd", meaning=""),
        Combination(first=0, last=2, form="abc", meaning="")])  # the last overlaps and is ignored by the drawing's levels
    blank = make_analysis("chido", [], definition="", explanation=" ", history=[])
    for analysis in (word, many, deep, blank):
        picture = Image.open(BytesIO(card.render(analysis, "es")))
        assert picture.size == (1920, 1080)
        tree = picture.crop((96, 160, 1120, 900)).convert("L")
        assert tree.getextrema()[0] < 120, analysis.word  # the left column has ink, not only paper and dots
        tall = Image.open(BytesIO(card.render(analysis, "es", "portrait"))).convert("L")
        assert tall.size == (1080, 1920), analysis.word
        assert tall.crop((64, 336, 1016, 1580)).getextrema()[0] < 120, analysis.word  # ink inside the safe area
        for unsafe in ((0, 0, 1080, 250), (0, 1580, 1080, 1920), (0, 0, 64, 1920), (1016, 0, 1080, 1920)):  # nothing under the stories' bars
            assert tall.crop(unsafe).getextrema()[0] > 200, (analysis.word, unsafe)
        preview = Image.open(BytesIO(og.render(analysis, "es")))
        assert preview.size == (1200, 630) and preview.crop((60, 150, 1140, 380)).convert("L").getextrema()[0] < 120, analysis.word
    font = card._font("piazzolla-italic-400.ttf", 24)
    assert card._drawable("βίος", font) and not card._drawable("شيء", font)  # Arabic falls back to its romanisation
    assert card._drawable("berȝe *baʀi", font)  # Middle English and Proto-Germanic letters come from the fallback font
    assert [f.path.endswith(card.FALLBACK) for _, f in card._runs("berȝe", font)] == [False, True, False]
    assert "".join(run for run, _ in card._runs("a𐌱b", font)) == "ab"  # Gothic is in no font: left out, not boxed
    assert card._drawable("*h₂ŕ̥tḱos *bʰer- ǵʰ ꝥ", font)  # Proto-Indo-European notation, nothing left out
    assert [run for run, _ in card._runs("ŕ̥t", font)] == ["ŕ̥", "t"]  # a fallback mark takes its letter along


def test_word_pages_never_ask_a_model(client, monkeypatch):
    monkeypatch.setattr(settings, "analyzer", "auto")
    client.get("/w/president")
    assert client.messages.calls == []


def test_a_word_page_with_no_word_is_not_indexed(client):
    html = client.get("/w/xqzzt").text
    assert 'content="noindex, follow"' in html and "<article" not in html


def test_the_query_is_escaped(client):
    html = client.get("/w/%3Cscript%3Ealert(1)%3C%2Fscript%3E").text
    assert "<script>alert(1)" not in html


def test_the_plain_search_form_redirects_to_the_word_address(client):
    response = client.get("/w/?q=árbol viejo", follow_redirects=False)
    assert response.status_code == 303 and response.headers["location"] == "/w/%C3%A1rbol%20viejo"
    assert client.get("/w/?q=", follow_redirects=False).headers["location"] == "/"


def test_crawler_files(client):
    base = settings.public_url
    robots = client.get("/robots.txt").text
    assert "User-agent: GPTBot" in robots and "User-agent: ClaudeBot" in robots and "Disallow: /api/" in robots
    assert f"Sitemap: {base}/sitemap.xml" in robots
    sitemap = client.get("/sitemap.xml")
    assert sitemap.headers["content-type"].startswith("application/xml")
    assert f"<loc>{base}/w/unearth</loc>" in sitemap.text and f"<loc>{base}/es/w/unearth</loc>" in sitemap.text
    llms = client.get("/llms.txt").text
    assert llms.startswith("# Unearth") and f"{base}/w/" in llms
    assert "{searchTerms}" in client.get("/opensearch.xml").text
    manifest = client.get("/manifest.webmanifest").json()
    assert manifest["short_name"] == "Unearth"
    for path in ("/static/og.png", "/static/og-en.png", "/static/icon.svg", "/static/icon-512.png", "/static/apple-touch-icon.png", "/favicon.ico"):
        assert client.get(path).status_code == 200, path


def test_a_word_page_without_its_summary_is_still_indexed_and_not_cached(client, monkeypatch):
    async def slow(*args, **kwargs):
        await asyncio.sleep(1)
        return {}

    monkeypatch.setattr(main, "PRERENDER_SECONDS", 0.05)
    monkeypatch.setattr(client.app.state.analyst, "analyze", slow)
    response = client.get("/w/president")
    assert 'content="noindex' not in response.text and "<article" not in response.text
    assert "<title>president: etymology and meaning | Unearth</title>" in response.text
    assert response.headers["cache-control"] == "no-store"


def test_placeholders_in_the_query_stay_text(client):
    html = client.get("/w/%7B%7Bprerender%7D%7D%20%7B%7Bhead%7D%7D").text
    assert html.count("<title>") == 1 and "{{prerender}}" in html


def test_server_strings_match_the_script():
    script = (Path(main.__file__).parent / "static" / "app.js").read_text(encoding="utf-8")
    # The strings the script rewrites in place (data-i18n…), plus the page title.
    shared = set(re.findall(r'data-i18n(?:-html|-aria|-placeholder)?="(\w+)"', seo.TEMPLATE + seo._intro("en"))) | {"title"}
    assert len(shared) > 15
    for ui, strings in seo.TEXT.items():
        block = script[script.index(f"  {ui}: {{"):]
        for key, value in strings.items():
            if key not in shared:
                continue
            found = re.search(rf"(?<![\w.]){key}: (['\"])(.*?)\1[,\n]", block)
            assert found and found.group(2) == value, (ui, key)


def test_exact_on_a_word_page_keeps_the_word_as_typed(client, monkeypatch):
    from tests import wikitext as wt
    from tests.test_api import PAGES

    monkeypatch.setitem(PAGES, "presidente", wt.PRESIDENTE_EN)
    monkeypatch.setitem(PAGES, "presidnete", "==Spanish==\n===Noun===\n# {{misspelling of|es|presidente}}\n")
    corrected = client.get("/es/w/presidnete?lang=es").text
    typed = client.get("/es/w/presidnete?lang=es&exact=1").text
    assert "<h2>presidente</h2>" in corrected
    assert "<h2>presidnete</h2>" in typed and "<h2>presidente</h2>" not in typed


def test_scripts_and_styles_carry_their_version(client):
    page = client.get("/").text
    for name in ("app.js", "styles.css", "fonts.css"):
        assert f'"/static/{name}?v=' in page, name  # a deploy reaches browsers that kept the old file
    assert client.get("/static/app.js?v=x").status_code == 200
