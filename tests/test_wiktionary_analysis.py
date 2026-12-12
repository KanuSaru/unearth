import asyncio

import httpx
import respx

from app.cache import TTLCache
from app.etymology import WordRequest
from app.wikitemplates import RawPart
from app.wiktionary import EN_SITE, ES_SITE, Wiktionary
from app.wiktionary_analysis import WiktionaryAnalyst, _with_ending, align
from tests import wikitext as wt

EN_PAGES = {
    "presidente": wt.PRESIDENTE_EN, "presidir": wt.PRESIDIR_EN, "-ente": wt.ENTE_EN, "corriendo": wt.CORRIENDO,
    "correr": wt.CORRER_EN, "niño": wt.NINO_EN, "president": wt.PRESIDENT, "puedo": wt.PUEDO, "poder": wt.PODER_EN,
    "immortal": wt.IMMORTAL,
}
ES_PAGES = {"presidente": wt.PRESIDENTE_ES, "correr": wt.CORRER_ES}


def parts(*forms):
    return [RawPart(f) for f in forms]


def test_align_matches_affixes_at_the_edges_and_gives_roots_the_rest():
    assert align("presidente", parts("presidir", "-ente")) == ["presid", "ente"]
    assert align("anticonstitucional", parts("anti-", "constitucional")) == ["anti", "constitucional"]
    assert align("running", parts("run", "-ing")) == ["runn", "ing"]
    assert align("philosophy", parts("philo-", "-sophy")) == ["philo", "sophy"]
    assert align("television", parts("tele-", "vision")) == ["tele", "vision"]


def test_align_fails_when_the_parts_dont_spell_the_word():
    assert align("immortal", parts("in-", "mortal")) is None  # in- became im-
    assert align("abc", parts("x-", "-y")) is None
    assert align("biology", parts("bio-", "-o-", "-logy")) is None  # the -o- is already in bio-
    assert align("acronym", parts("acro-", "-onym")) is None  # the o can't belong to both


def test_an_inflected_form_keeps_what_it_shares_with_the_lemma_and_adds_its_ending():
    assert _with_ending("corriendo", "correr", [("correr", 0)]) == [("corr", 0), ("iendo", "ending")]
    assert _with_ending("prometió", "prometer", [("promet", 0), ("er", 1)]) == [("promet", 0), ("ió", "ending")]
    assert _with_ending("fui", "ir", [("ir", 0)]) is None
    assert _with_ending("puedo", "poder", [("poder", 0)]) is None  # not p + uedo


def analyze(words, ui, lang):
    async def go():
        async with httpx.AsyncClient() as http:
            wiktionary = Wiktionary(http, TTLCache(100, 600))
            lookups = await wiktionary.lookup_many(words, lang, fallback=ui)
            requests = [WordRequest(word=w, lang=x.lang, lemma=x.lemma, entries=x.entries) for w, x in lookups.items()]
            return await WiktionaryAnalyst(wiktionary).analyze(requests, ui)

    return asyncio.run(go())


def mock_wiktionary():
    def answer(pages):
        return lambda r: httpx.Response(200, json=wt.query_response({t: pages.get(t) for t in r.url.params["titles"].split("|")}))

    return respx.get(f"https://{EN_SITE}/w/api.php").mock(side_effect=answer(EN_PAGES)), respx.get(
        f"https://{ES_SITE}/w/api.php"
    ).mock(side_effect=answer(ES_PAGES))


@respx.mock
def test_a_word_split_into_parts_with_their_origins():
    en, es = mock_wiktionary()
    word = analyze(["presidente"], "en", "es")["presidente"]

    assert [(p.segment, p.kind) for p in word.parts] == [("presid", "root"), ("ente", "suffix")]
    assert [(p.origin_language, p.origin_form, p.meaning) for p in word.parts] == [
        ("Latin", "praesideō", "to preside"),
        ("Latin", "-ēns", "forms adjectives and nouns of agent from verbs"),
    ]
    # Short senses stand in the literal reading; a long definition gives way to the part itself.
    assert word.literal_meaning == "to preside + ente"
    # The longer chain (Spanish Wiktionary's) makes the history, oldest first.
    assert [h.form for h in word.history] == ["*sed-", "sedere", "praesidere", "praesidens", "presidente"]
    assert word.definition == "president, head (leader)"
    assert word.explanation.startswith("Learned borrowing from Latin praesidēns (“presiding over”)")
    assert word.sourced and word.confidence == "high" and word.note == ""
    # Words, then the parts' pages (one request), then Spanish Wiktionary.
    assert en.call_count == 2 and es.call_count == 1


@respx.mock
def test_a_spanish_reader_gets_spanish_wiktionary_first():
    mock_wiktionary()
    word = analyze(["presidente"], "es", "es")["presidente"]
    assert word.definition == "Jefe de estado en algunos sistemas republicanos de gobierno."
    assert word.explanation == "Del latín praesidens, participio del latín praesidere, y este del latín sedere, del protoindoeuropeo *sed-."
    assert word.parts[0].origin_language == "latín"


@respx.mock
def test_an_inflected_form_is_cut_against_its_lemma():
    mock_wiktionary()
    word = analyze(["corriendo"], "en", "es")["corriendo"]
    assert word.lemma == "correr"
    assert [(p.segment, p.kind) for p in word.parts] == [("corr", "root"), ("iendo", "ending")]
    assert (word.parts[0].origin_language, word.parts[0].origin_form) == ("Latin", "currere")
    assert [h.form for h in word.history] == ["currere", "correr", "correr"]
    assert word.note == ""  # split into root + ending, so no "single root" note


@respx.mock
def test_a_word_without_parts_is_one_root_from_its_source():
    mock_wiktionary()
    word = analyze(["president"], "en", "en")["president"]
    [part] = word.parts
    assert (part.segment, part.origin_language, part.origin_form, part.meaning) == ("president", "Latin", "praesidēns", "presiding over")
    assert "single root" in word.note and word.literal_meaning == ""


@respx.mock
def test_hedged_origins_stay_out_of_the_history():
    mock_wiktionary()
    word = analyze(["niño"], "en", "es")["niño"]
    assert [h.form for h in word.history] == ["*ninnus", "ninno", "niño"]
    assert word.parts[0].origin_form == "*ninnus"


@respx.mock
def test_a_word_wiktionary_does_not_know():
    mock_wiktionary()
    word = analyze(["qzxa"], "en", "en")["qzxa"]
    assert word.parts == [] and word.history == [] and not word.sourced and word.confidence == "low"


@respx.mock
def test_an_irregular_form_is_shown_whole_as_a_form_of_its_lemma():
    mock_wiktionary()
    word = analyze(["puedo"], "es", "es")["puedo"]
    assert word.lemma == "poder"
    [part] = word.parts
    assert (part.segment, part.origin_language, part.origin_form) == ("puedo", "español", "poder")
    assert "«poder»" in word.note


@respx.mock
def test_parts_that_dont_spell_the_word_are_named_in_a_note():
    mock_wiktionary()
    word = analyze(["immortal"], "en", "en")["immortal"]
    assert [p.segment for p in word.parts] == ["immortal"]
    assert word.note == "Wiktionary analyses it as in- + mortal, but those parts don't match the word letter by letter."
    assert word.confidence != "high"


def test_pointer_definitions_are_skipped_on_both_wiktionaries():
    from app.wiktionary import Entry
    from app.wiktionary_analysis import sketch

    es = Entry(site=ES_SITE, title="-ente", url="u", text=";1: {{variante anticuada|-iente}}.\n;2: Que hace algo.", has_etymology=False)
    en = Entry(site=EN_SITE, title="philo-", url="u", text="# {{lb|en|rare}} {{alternative form of|en|phil-}}", has_etymology=False)
    assert sketch(es, "es").definitions == ["Que hace algo."]
    assert sketch(en, "en").definitions == []


def test_a_word_whose_first_sense_is_slang_is_colloquial():
    from app.wiktionary import Entry
    from app.wiktionary_analysis import _informal, sketch

    assert _informal("{{lb|es|Spain|colloquial}} cool")
    assert _informal("{{lb|en|slang|originally|AAVE}} charm")
    assert not _informal("{{lb|en|obsolete}} calmly audacious")
    assert not _informal("Of a mildly low temperature.")
    slang = Entry(site=EN_SITE, title="chido", url="u", has_etymology=True,
                  text="## Adjective\n# {{lb|es|Mexico|colloquial|slang}} cool, awesome")
    plain = Entry(site=EN_SITE, title="cool", url="u", has_etymology=True,
                  text="## Adjective\n# Of a mildly low temperature.\n# {{lb|en|slang}} fashionable")
    assert sketch(slang, "es").informal
    assert not sketch(plain, "en").informal  # a slang sense further down doesn't make the word slang


def test_the_card_of_a_slang_word_says_it_is_colloquial():
    from app.wiktionary import Entry
    from app.wiktionary_analysis import sketch

    slang = Entry(site=EN_SITE, title="chido", url="u", has_etymology=True,
                  text="## Adjective\n# {{lb|es|Mexico|colloquial|slang}} cool, awesome")
    analyst = WiktionaryAnalyst(None)
    request = WordRequest(word="chido", lang="es", lemma="chido", entries=[slang])
    assert analyst._build(request, [sketch(slang, "es")], {}, "es").usage == "colloquial"
    plain = Entry(site=EN_SITE, title="mesa", url="u", has_etymology=True, text="## Noun\n# table")
    request = WordRequest(word="mesa", lang="es", lemma="mesa", entries=[plain])
    assert analyst._build(request, [sketch(plain, "es")], {}, "es").usage == "standard"
