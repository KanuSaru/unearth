import asyncio

import anthropic
import pytest

from app.etymology import Etymologist, EtymologyError, WordRequest, build_prompt
from app.wiktionary import Entry
from tests.conftest import make_analysis

ENTRY = Entry(site="en.wiktionary.org", title="correr", url="u", text="## Etymology\n{{inh|es|la|currere}}", has_etymology=True)


def words():
    return [WordRequest(word="corriendo", lang="es", lemma="correr", entries=[ENTRY]), WordRequest(word="zzq", lang="es", lemma="zzq", entries=[])]


def test_prompt_lists_each_word_with_its_sources():
    prompt = build_prompt(words(), "en")
    assert prompt.startswith("Reader's language: English.")
    assert '<word text="corriendo" language="Spanish" lemma="correr">' in prompt
    assert "{{inh|es|la|currere}}" in prompt
    assert "(No Wiktionary entry was found.)" in prompt


def test_request_uses_structured_output_effort_and_fallbacks(fake_claude):
    client, messages = fake_claude
    result = asyncio.run(Etymologist(client, "claude-opus-5-5", effort="medium").analyze(words(), "es"))
    call = messages.calls[0]
    assert call["model"] == "claude-opus-5-5"
    assert call["output_config"] == {"effort": "medium"}
    assert call["output_format"].__name__ == "Analysis"
    assert call["fallbacks"] == "default" and call["betas"] == ["server-side-fallback-2026-07-01"]
    assert set(result) == {"corriendo", "zzq"}


def test_fallbacks_can_be_turned_off(fake_claude):
    client, messages = fake_claude
    asyncio.run(Etymologist(client, "m", fallbacks=False).analyze(words(), "es"))
    assert "fallbacks" not in messages.calls[0] and "betas" not in messages.calls[0]


def test_answers_for_unknown_words_are_dropped(fake_claude):
    client, messages = fake_claude
    messages.analyses["corriendo"] = make_analysis("otra")
    result = asyncio.run(Etymologist(client, "m").analyze(words(), "es"))
    assert "otra" not in result


@pytest.mark.parametrize(("stop_reason", "code"), [("refusal", "refused"), ("max_tokens", "incomplete")])
def test_unusable_answers_raise(fake_claude, stop_reason, code):
    client, messages = fake_claude
    messages.stop_reason = stop_reason
    with pytest.raises(EtymologyError) as error:
        asyncio.run(Etymologist(client, "m").analyze(words(), "es"))
    assert error.value.code == code


@pytest.mark.parametrize(
    "error",
    # The SDK raises TypeError when it finds neither an API key nor an `ant auth login` profile.
    [anthropic.AnthropicError("client error"), TypeError("Could not resolve authentication method")],
)
def test_client_errors_such_as_missing_credentials_are_reported(fake_claude, error):
    client, messages = fake_claude
    messages.stop_reason = error
    with pytest.raises(EtymologyError) as error:
        asyncio.run(Etymologist(client, "m").analyze(words(), "es"))
    assert error.value.code == "unavailable"


def test_other_type_errors_are_bugs_and_are_not_hidden(fake_claude):
    client, messages = fake_claude
    messages.stop_reason = TypeError("parse() got an unexpected keyword argument 'fallbacks'")
    with pytest.raises(TypeError):
        asyncio.run(Etymologist(client, "m").analyze(words(), "es"))


def test_segments_lose_stray_hyphens_and_must_spell_the_word(fake_claude):
    client, messages = fake_claude
    messages.analyses["corriendo"] = make_analysis("corriendo", [("corr-", "root"), ("-iendo", "ending")])
    messages.analyses["zzq"] = make_analysis("zzq", [("zz", "root"), ("qq", "suffix")])
    result = asyncio.run(Etymologist(client, "m").analyze(words(), "es"))
    assert [p.segment for p in result["corriendo"].parts] == ["corr", "iendo"]
    assert "zzq" not in result  # cut wrong: left for Wiktionary


def test_a_word_not_in_use_keeps_its_parts_but_no_history_or_certainty(fake_claude):
    client, messages = fake_claude
    messages.analyses["zzq"] = make_analysis(
        "zzq", [("z", "prefix"), ("zq", "root")], is_word=True, usage="not_in_use", confidence="high"
    )
    result = asyncio.run(Etymologist(client, "m").analyze(words(), "es"))
    coined = result["zzq"]
    assert [p.segment for p in coined.parts] == ["z", "zq"]
    assert (coined.is_word, coined.usage, coined.confidence, coined.history) == (False, "not_in_use", "low", [])
    assert result["corriendo"].history  # a word in use keeps its own


def test_prompt_covers_colloquial_and_coined_words():
    from app.etymology import SYSTEM_PROMPT

    assert '"colloquial"' in SYSTEM_PROMPT and '"not_in_use"' in SYSTEM_PROMPT
    assert "only parts that exist" in SYSTEM_PROMPT


def test_a_non_word_is_marked_not_in_use_and_loses_a_literal_reading_without_parts(fake_claude):
    client, messages = fake_claude
    messages.analyses["zzq"] = make_analysis("zzq", [], is_word=False, usage="standard", literal_meaning="not applicable")
    coined = asyncio.run(Etymologist(client, "m").analyze(words(), "es"))["zzq"]
    assert (coined.is_word, coined.usage, coined.parts, coined.literal_meaning) == (False, "not_in_use", [], "")


def test_combinations_keep_only_a_tree_over_the_parts_innermost_first():
    from app.etymology import Combination, nested

    c = lambda a, b: Combination(first=a, last=b, form=f"{a}-{b}", meaning="")
    # bio + de + grad + able: degradable (1-3) holds gradable (2-3); 0-1 crosses 1-3.
    kept = nested([c(1, 3), c(2, 3), c(0, 1), c(2, 3), c(3, 3), c(2, 5), c(0, 3)], 4)
    assert [(k.first, k.last) for k in kept] == [(2, 3), (1, 3)]
    assert nested([c(0, 1)], 2) == []  # the whole word is the node itself


def test_combinations_reach_the_card(fake_claude):
    from app.etymology import Combination

    client, messages = fake_claude
    messages.analyses["corriendo"] = make_analysis(
        "corriendo", [("co", "prefix"), ("rr", "root"), ("iendo", "ending")],
        combinations=[Combination(first=1, last=2, form="rriendo", meaning="x"), Combination(first=0, last=2, form="todo", meaning="")],
    )
    result = asyncio.run(Etymologist(client, "m").analyze(words(), "es"))
    assert [(k.first, k.last) for k in result["corriendo"].combinations] == [(1, 2)]
