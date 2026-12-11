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


def test_client_errors_such_as_missing_credentials_are_reported(fake_claude):
    client, messages = fake_claude
    messages.stop_reason = anthropic.AnthropicError("Could not resolve authentication method")
    with pytest.raises(EtymologyError) as error:
        asyncio.run(Etymologist(client, "m").analyze(words(), "es"))
    assert error.value.code == "unavailable"
