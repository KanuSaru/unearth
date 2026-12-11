import asyncio

import httpx
import respx

from app.cache import TTLCache
from app.wiktionary import EN_SITE, ES_SITE, Wiktionary, extract_entry, page_languages, split_languages
from tests import wikitext as wt

EN_API = f"https://{EN_SITE}/w/api.php"
ES_API = f"https://{ES_SITE}/w/api.php"


def run(coro):
    return asyncio.run(coro)


def make_client() -> tuple[Wiktionary, httpx.AsyncClient]:
    http = httpx.AsyncClient()
    return Wiktionary(http, TTLCache(100, 600), max_chars=4000, max_wait=1.0), http


def titles_of(request: httpx.Request) -> list[str]:
    return request.url.params["titles"].split("|")


def test_extract_entry_keeps_etymology_and_definitions_only():
    lines = split_languages(EN_SITE, wt.PRESIDENT)["en"]
    text, has_etymology, lemma = extract_entry(EN_SITE, lines, "en", 4000)
    assert has_etymology and lemma is None
    assert "{{der|en|la|praesidēns||presiding over}}" in text
    assert "# The head of state of a republic." in text  # links reduced to their label
    for noise in ("IPA", "R:OED", "ux|en", "quote-book", "trans-top", "{{wp}}", "Category", "French"):
        assert noise not in text


def test_extract_entry_finds_the_lemma_of_an_inflected_form():
    lines = split_languages(EN_SITE, wt.CORRIENDO)["es"]
    text, has_etymology, lemma = extract_entry(EN_SITE, lines, "es", 4000)
    assert (has_etymology, lemma) == (False, "correr")


def test_spanish_wiktionary_sections_use_templates():
    sections = split_languages(ES_SITE, wt.CORRER_ES)
    text, has_etymology, _ = extract_entry(ES_SITE, sections["es"], "es", 4000)
    assert has_etymology
    assert "{{etimología|la|currere}}" in text
    assert ";1: Desplazarse rápidamente." in text
    assert "ejemplo" not in text


def test_long_text_is_cut():
    lines = split_languages(EN_SITE, wt.PRESIDENT)["en"]
    text, _, _ = extract_entry(EN_SITE, lines, "en", 60)
    assert len(text) <= 64 and text.endswith("[…]")


def test_page_languages():
    assert page_languages(EN_SITE, wt.ANIMAL) == {"en", "es"}
    assert page_languages(EN_SITE, wt.PRESIDENT) == {"en"}


@respx.mock
def test_lookup_follows_the_lemma_and_adds_spanish_wiktionary():
    def en(request):
        pages = {"corriendo": wt.CORRIENDO, "correr": wt.CORRER_EN}
        return httpx.Response(200, json=wt.query_response({t: pages.get(t) for t in titles_of(request)}))

    en_route = respx.get(EN_API).mock(side_effect=en)
    es_route = respx.get(ES_API).mock(return_value=httpx.Response(200, json=wt.query_response({"correr": wt.CORRER_ES})))
    client, http = make_client()

    result = run(client.lookup_many(["corriendo"], "es", fallback="es"))["corriendo"]
    run(http.aclose())

    assert result.lemma == "correr"
    assert [e.site for e in result.entries] == [EN_SITE, ES_SITE]
    assert result.entries[0].url == "https://en.wiktionary.org/wiki/correr#Spanish"
    assert result.entries[1].url == "https://es.wiktionary.org/wiki/correr#Espa%C3%B1ol"
    assert en_route.call_count == 2 and es_route.call_count == 1
    assert titles_of(es_route.calls[0].request) == ["correr"]


@respx.mock
def test_one_request_for_many_words_and_the_cache_spares_the_next():
    route = respx.get(EN_API).mock(
        return_value=httpx.Response(200, json=wt.query_response({"president": wt.PRESIDENT, "animal": wt.ANIMAL, "zzq": None}))
    )
    client, http = make_client()
    first = run(client.lookup_many(["president", "animal", "zzq"], "en", fallback="en"))
    second = run(client.lookup_many(["president", "animal", "zzq"], "en", fallback="en"))
    run(http.aclose())

    assert route.call_count == 1
    assert first["zzq"].entries == [] and second["president"].entries[0].has_etymology


@respx.mock
def test_auto_language_uses_the_only_entry_or_the_fallback():
    respx.get(EN_API).mock(return_value=httpx.Response(200, json=wt.query_response({"president": wt.PRESIDENT, "animal": wt.ANIMAL})))
    respx.get(ES_API).mock(return_value=httpx.Response(200, json=wt.query_response({"animal": None})))
    client, http = make_client()
    result = run(client.lookup_many(["president", "animal"], None, fallback="es"))
    run(http.aclose())
    assert result["president"].lang == "en"
    assert result["animal"].lang == "es"  # both languages have it: the reader's language wins


@respx.mock
def test_redirects_and_normalized_titles_map_back_to_the_word():
    respx.get(EN_API).mock(
        return_value=httpx.Response(
            200,
            json=wt.query_response({"President": wt.PRESIDENT}, redirects=[{"from": "presidente_", "to": "President"}]),
        )
    )
    client, http = make_client()
    pages = run(client.pages(EN_SITE, ["presidente_"]))
    run(http.aclose())
    assert pages["presidente_"] == wt.PRESIDENT


@respx.mock
def test_throttling_is_retried_then_given_up_without_caching():
    route = respx.get(EN_API).mock(
        side_effect=[
            httpx.Response(429, headers={"Retry-After": "0"}),
            httpx.Response(200, json=wt.query_response({"president": wt.PRESIDENT})),
        ]
    )
    client, http = make_client()
    assert run(client.pages(EN_SITE, ["president"]))["president"] == wt.PRESIDENT
    assert route.call_count == 2

    route.side_effect = None
    route.return_value = httpx.Response(429, headers={"Retry-After": "60"})  # too long to wait
    assert run(client.pages(EN_SITE, ["animal"])) == {}  # left out, not cached as missing
    run(http.aclose())


def test_synonym_templates_are_not_followed_as_lemmas():
    page = "==Spanish==\n===Noun===\n# {{synonym of|es|automóvil}}\n"
    _, _, lemma = extract_entry(EN_SITE, split_languages(EN_SITE, page)["es"], "es", 4000)
    assert lemma is None
    page = "==English==\n===Verb===\n# {{en-past of|run}}\n"
    _, _, lemma = extract_entry(EN_SITE, split_languages(EN_SITE, page)["en"], "en", 4000)
    assert lemma == "run"


@respx.mock
def test_pages_held_back_by_a_continue_answer_are_not_cached_as_missing():
    answer = wt.query_response({"president": wt.PRESIDENT})
    answer["query"]["pages"].append({"title": "animal"})  # no revisions: content held back
    answer["continue"] = {"rvcontinue": "123", "continue": "||"}
    respx.get(EN_API).mock(return_value=httpx.Response(200, json=answer))
    client, http = make_client()
    pages = run(client.pages(EN_SITE, ["president", "animal"]))
    run(http.aclose())
    assert set(pages) == {"president"}


@respx.mock
def test_a_failed_request_marks_the_lookup_incomplete():
    respx.get(EN_API).mock(return_value=httpx.Response(500))
    client, http = make_client()
    lookup = run(client.lookup_many(["president"], "en", fallback="en"))["president"]
    run(http.aclose())
    assert lookup.entries == [] and lookup.complete is False
