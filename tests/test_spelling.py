import asyncio

import httpx
import respx

from app.cache import TTLCache
from app.spelling import Correction, Speller, close_enough, distance, misspelling_target, spelling_variants
from app.wiktionary import EN_SITE, ES_SITE, Entry, Wiktionary
from tests import wikitext as wt

UNBELEIVABLE = """==English==
===Adjective===
{{en-adj}}

# {{misspelling of|en|unbelievable}}.
"""

ARBOL_ES = """== {{lengua|es}} ==
{{pron-graf}}

=== {{sustantivo masculino|es}} ===
;1: {{grafía obsoleta|árbol}}.
"""

ARBOL_EN = """==English==
===Etymology===
From ''[[chile de arbol]]''.

===Noun===
# A small and potent kind of Mexican chili pepper.
"""

SPANISH_NOUN = """==Spanish==
===Etymology===
From {{inh|es|la|{form}}}.

===Noun===
# {gloss}
"""

EN_PAGES = {
    "unbeleivable": UNBELEIVABLE,
    "unbelievable": "==English==\n===Etymology===\n{{af|en|un-|believable}}\n\n===Adjective===\n# Not to be believed.\n",
    "arbol": ARBOL_EN,
    "árbol": SPANISH_NOUN.format(form="arbor", gloss="tree"),
    "acción": SPANISH_NOUN.format(form="actio", gloss="action"),
    "presidente": wt.PRESIDENTE_EN,
    "television": "==English==\n===Etymology===\n{{af|en|tele-|vision}}\n\n===Noun===\n# A TV set.\n",
    "televisión": SPANISH_NOUN.format(form="televisio", gloss="television"),
}
ES_PAGES = {"arbol": ARBOL_ES, "presidente": wt.PRESIDENTE_ES, "perro": "== {{lengua|es}} ==\n=== Etimología ===\nx\n=== {{sustantivo masculino|es}} ===\n;1: Mamífero doméstico.\n"}


def test_distance_counts_a_swap_as_one_edit():
    assert distance("presidnete", "presidente") == 1
    assert distance("kitten", "sitting") == 3
    assert distance("", "abc") == 3


def test_variants_add_or_move_one_accent():
    assert set(spelling_variants("arbol")) == {"árbol", "arból"}
    assert "niño" in spelling_variants("nino")
    assert "acción" in spelling_variants("accion")
    assert "camión" in spelling_variants("cámion")  # the wrong accent removed, the right one added
    assert spelling_variants("xyz") == []


def test_search_results_must_be_close_lowercase_single_words():
    assert close_enough("presidnete", "presidente")
    assert not close_enough("presidnete", "presidential")
    assert not close_enough("teh", "Tehran")  # a proper noun
    assert not close_enough("cas", "casa blanca")  # a phrase
    assert not close_enough("casa", "casa")  # what was typed


def test_a_page_that_only_points_to_the_right_spelling():
    en = Entry(EN_SITE, "unbeleivable", "", "# {{misspelling of|en|unbelievable}}.", False)
    es = Entry(ES_SITE, "arbol", "", ";1: {{grafía obsoleta|árbol}}.", False)
    real = Entry(EN_SITE, "arbol", "", "# A small and potent kind of Mexican chili pepper.", True)
    assert misspelling_target(en) == "unbelievable"
    assert misspelling_target(es) == "árbol"
    assert misspelling_target(real) is None


def correct(words, lang, ui, search=(), names=frozenset()):
    async def go():
        async with httpx.AsyncClient() as http:
            wiktionary = Wiktionary(http, TTLCache(100, 600))
            lookups = await wiktionary.lookup_many(words, lang, fallback=ui)
            return await Speller(wiktionary).correct(lookups, lang, ui, frozenset(names))

    def answer(pages):
        def respond(request):
            if request.url.params.get("action") == "opensearch":
                return httpx.Response(200, json=[request.url.params["search"], list(search), [], []])
            titles = request.url.params["titles"].split("|")
            return httpx.Response(200, json=wt.query_response({t: pages.get(t) for t in titles}))

        return respond

    with respx.mock:
        respx.get(f"https://{EN_SITE}/w/api.php").mock(side_effect=answer(EN_PAGES))
        respx.get(f"https://{ES_SITE}/w/api.php").mock(side_effect=answer(ES_PAGES))
        return asyncio.run(go())


def test_a_known_misspelling_goes_to_the_word_it_points_to():
    assert correct(["unbeleivable"], "en", "en") == {"unbeleivable": Correction("unbelievable", "en")}


def test_a_missing_accent_is_put_back():
    assert correct(["accion"], "es", "es") == {"accion": Correction("acción", "es")}
    assert correct(["arbol"], "es", "es") == {"arbol": Correction("árbol", "es")}  # its page says it's obsolete


def test_a_word_of_the_other_language_only_gets_a_suggestion():
    # "arbol" is an English word (a chili pepper), but a Spanish reader probably meant árbol;
    # "television" is right as it is. Both are analysed as typed.
    assert correct(["arbol"], None, "es") == {"arbol": Correction("árbol", "es", sure=False)}
    assert correct(["television"], None, "es") == {"television": Correction("televisión", "es", sure=False)}
    assert correct(["arbol"], None, "en") == {}


def test_other_typos_use_wiktionarys_fuzzy_search():
    found = correct(["presidnete"], "es", "es", search=["presidential", "presidente", "Presidente"])
    assert found == {"presidnete": Correction("presidente", "es")}


def test_a_match_only_spanish_wiktionary_has_is_kept():
    assert correct(["pero"], "es", "es", search=["perro"]) == {"pero": Correction("perro", "es")}


def test_names_are_not_searched_for_near_spellings():
    assert correct(["pedro"], "es", "es", search=["perro"], names={"pedro"}) == {}


def test_words_with_an_entry_or_without_a_close_match_are_left_alone():
    assert correct(["presidente"], "es", "es") == {}
    assert correct(["xqzzt"], "es", "es", search=["xyz"]) == {}
