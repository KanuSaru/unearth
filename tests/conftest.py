"""Test setup: no network, no real Claude calls."""

import os

os.environ["ENVIRONMENT"] = "test"
os.environ.setdefault("ANTHROPIC_API_KEY", "test-key")  # never used: Claude is faked

from types import SimpleNamespace  # noqa: E402

import pytest  # noqa: E402

from app.etymology import Analysis, Part, Step, WordAnalysis  # noqa: E402


def make_analysis(word: str, parts: list[tuple[str, str]] | None = None, **overrides) -> WordAnalysis:
    """A plausible WordAnalysis for ``word``; parts are (segment, kind) pairs."""
    parts = [(word, "root")] if parts is None else parts
    data = dict(
        word=word,
        lemma=word,
        is_word=True,
        usage="standard",
        usage_note="",
        parts=[Part(segment=s, kind=k, origin_language="latín", origin_form=s, meaning="significado") for s, k in parts],
        combinations=[],
        literal_meaning="sentido literal",
        definition="definición",
        explanation="explicación",
        history=[Step(language="latín", form=word, gloss="glosa")],
        confidence="high",
        sourced=True,
        note="",
    )
    data.update(overrides)
    return WordAnalysis(**data)


class FakeMessages:
    """Stands in for client.beta.messages: records each call, returns a canned answer."""

    def __init__(self) -> None:
        self.calls: list[dict] = []
        self.stop_reason = "end_turn"
        self.analyses: dict[str, WordAnalysis] = {}

    async def parse(self, **kwargs):
        self.calls.append(kwargs)
        words = [line.split('text="')[1].split('"')[0] for line in kwargs["messages"][0]["content"].splitlines() if line.startswith("<word ")]
        if self.stop_reason == "max_tokens":
            Analysis.model_validate_json('{"words": [{"word": "cut off')  # raises like the SDK does
        if isinstance(self.stop_reason, Exception):
            raise self.stop_reason
        parsed = Analysis(words=[self.analyses.get(w) or make_analysis(w) for w in words])
        if self.stop_reason != "end_turn":
            parsed = None
        return SimpleNamespace(stop_reason=self.stop_reason, stop_details=None, parsed_output=parsed)


@pytest.fixture
def fake_claude():
    messages = FakeMessages()
    return SimpleNamespace(beta=SimpleNamespace(messages=messages)), messages
