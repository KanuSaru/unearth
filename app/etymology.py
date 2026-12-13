"""Turning Wiktionary's etymologies into a structured breakdown with Claude.

One request covers every word of the input. Claude reads the Wiktionary
excerpts (wikitext) and answers with a JSON object that matches ``Analysis``:
the word cut into prefixes, roots and suffixes, each with its origin and
meaning, plus a literal meaning, a short definition and the word's history.
"""

import logging
from dataclasses import dataclass
from typing import Literal

import anthropic
from pydantic import BaseModel, Field, ValidationError

from app.text import Lang
from app.wiktionary import Entry

log = logging.getLogger(__name__)

UiLang = Literal["en", "es"]


class Part(BaseModel):
    """One morpheme of the word."""

    segment: str = Field(description="The morpheme as spelled in the analysed word, e.g. 'bio' or 'dad'.")
    kind: Literal["prefix", "root", "suffix", "infix", "interfix", "ending", "combining_form"]
    origin_language: str = Field(description="Language the morpheme comes from, named in the reader's language.")
    origin_form: str = Field(description="Its form in that language, e.g. 'prae' or 'βίος (bíos)'.")
    meaning: str = Field(description="What it meant, in a few words.")


class Combination(BaseModel):
    """A form made by joining neighbouring parts before the whole word was made."""

    first: int = Field(description="Number of its first part, counting the parts from 0.")
    last: int = Field(description="Number of its last part (inclusive).")
    form: str = Field(description="The form they make, e.g. 'constructor' in deconstructor or 'degradable' in biodegradable.")
    meaning: str = Field(description="What that form means, in a few words.")


class Step(BaseModel):
    """One stage in the word's history."""

    language: str
    form: str
    gloss: str


class WordAnalysis(BaseModel):
    """The etymological breakdown of one word."""

    word: str = Field(description="The word exactly as given in the request.")
    lemma: str
    is_word: bool = Field(description="True for a word in use in the stated language, standard or colloquial.")
    usage: Literal["standard", "colloquial", "not_in_use"] = Field(
        description="standard: general language; colloquial: mainly informal (slang, regional, internet); not_in_use: not a word people use."
    )
    usage_note: str = Field(description="Colloquial: where, by whom and since when it is used. Not in use: that it isn't. Else empty.")
    parts: list[Part]
    combinations: list[Combination] = Field(
        description="The intermediate forms, innermost first: parts joined into a word before the whole was made. Empty when the parts joined at once."
    )
    literal_meaning: str
    definition: str
    explanation: str
    history: list[Step] = Field(description="Oldest stage first, ending with the modern word.")
    confidence: Literal["high", "medium", "low"]
    sourced: bool = Field(description="True when the Wiktionary excerpts support the breakdown.")
    note: str = Field(description="Caveats: spelling changes, disputed origins. Empty when none.")


class Analysis(BaseModel):
    words: list[WordAnalysis]


LANGUAGE_NAMES = {"en": "English", "es": "Spanish"}

SYSTEM_PROMPT = """\
You are an etymologist writing for students and the general public. For each word you receive, \
explain where it comes from by breaking it into its parts (prefixes, roots, suffixes, endings), so \
that anyone can grasp the word's sense from its etymology.

Each word comes with excerpts from Wiktionary in raw wikitext. Read etymology templates as an \
expert would: {{inh|es|la|currere}} means "inherited from Latin currere", {{der|...}} "derived from", \
{{bor|...}} "borrowed from", {{af|en|bio-|degradable}} or {{prefix|...}} / {{suffix|...}} give the \
word's parts, and {{etimología|la|praesidens}} on Spanish Wiktionary means "from Latin praesidens".

How to write the breakdown:
- Segment the word exactly as given, in order: the segments joined together must spell the word \
(ignoring case). An inflected form keeps its inflection as an "ending" part (corriendo = corr + \
iendo). When the modern spelling changed a part (in- became im- in "immortal"), segment by the \
modern spelling and explain the change in the note.
- A word with no internal structure is a single "root" part; still give its origin.
- For each part give the language it comes from, its form there and its meaning. Name languages \
and write every explanation in the reader's language. The form and meaning are those of that \
segment alone, never of the whole word.
- A word borrowed from another language and adapted (limerencia from English limerence) is cut by \
the parts of the word it was borrowed from, each traced to its own origin (limer + encia: limer-, \
coined by Dorothy Tennov in 1977 without a source; -encia, from Latin -entia), or kept as a single \
root when that word has no parts. The borrowing itself goes in the explanation and the history.
- combinations: how the word was built, step by step, when it was not made from all its parts at once. Each entry joins neighbouring parts (numbered from 0) into a form that exists on its own: deconstructor = de (0) + construct (1) + or (2) was made as de + constructor, so give {first: 1, last: 2, form: "constructor"}; biodegradable gives {first: 1, last: 3, form: "degradable"} when its parts are bio, de, grad, able. List the innermost first; entries may nest but never overlap partly, and none covers the whole word. Leave it empty for a word made in one go, or when unsure.
- literal_meaning: what the parts say when read together ("the one who sits in front").
- definition: the current meaning in one plain sentence.
- explanation: two to four sentences on how the literal sense led to today's meaning.
- history: the chain of forms, oldest first, ending with the modern word; at most six steps.
- Base the analysis on the excerpts. When they are missing or silent on a point, you may rely on \
well-established scholarship, but then set sourced to false and lower the confidence. Never invent \
a form or an origin: when the origin is unknown or disputed, say so in the note and set confidence \
to low.
- usage: "standard" for a word of the general language; "colloquial" for one used mainly in \
informal speech: slang, regional or internet use (guay, chido, rizz, ghosting). A standard word with \
one slang sense stays "standard". Colloquial words are words: is_word is true, the definition gives \
the colloquial meaning, and usage_note says where, by whom and since when it is used ("Spain, informal"; \
"internet slang, early 2020s"). Slang origins are often uncertain: say what is known, put the doubts \
in the note and lower the confidence. usage_note is empty for standard words.
- An item that nobody uses but that is built from real parts of the language (a coinage such as \
"desenamorable" or "unsadden"): set is_word to false and usage to "not_in_use", and still break it \
into the real prefixes, roots and suffixes it is made of, each with its true origin and meaning. \
literal_meaning and definition say what it would mean if someone used it; explanation says that it \
is not an established word and how its parts would combine; usage_note says it is not in use; history is \
empty, confidence low, sourced false. Use only parts that exist, with the meanings they really have; \
never give it a history or an origin of its own. A word with a Wiktionary entry of its own in \
the stated language is in use, however rare: it is not "not_in_use".
- An item with no real parts (asdfg), or a word of another language: is_word false, usage \
"not_in_use", parts empty; for a word of another language, name that language in the note.

Return one entry per word, in the order received, with "word" copied exactly."""


class EtymologyError(Exception):
    """The model (Claude or Gemini) could not produce an analysis.

    ``code``: busy (rate limited), unavailable (no key or credits, an outage),
    refused (declined or blocked), incomplete (cut off or malformed)."""

    def __init__(self, code: str, retry_after: float | None = None) -> None:
        super().__init__(code)
        self.code = code
        self.retry_after = retry_after  # seconds the provider asked to wait, when it said


@dataclass
class WordRequest:
    """A word to analyse, with its language, lemma and Wiktionary sources."""

    word: str
    lang: Lang
    lemma: str
    entries: list[Entry]


def build_prompt(words: list[WordRequest], ui: UiLang) -> str:
    """The user message: the reader's language, then each word and its sources."""
    blocks = [f"Reader's language: {LANGUAGE_NAMES[ui]}.", ""]
    for item in words:
        blocks.append(f'<word text="{item.word}" language="{LANGUAGE_NAMES[item.lang]}" lemma="{item.lemma}">')
        if not item.entries:
            blocks.append("(No Wiktionary entry was found.)")
        for entry in item.entries:
            blocks.append(f'<source site="{entry.site}" page="{entry.title}">\n{entry.text}\n</source>')
        blocks.append("</word>")
    return "\n".join(blocks)


def nested(combinations: list[Combination], n: int) -> list[Combination]:
    """The combinations that make a tree over ``n`` parts, innermost first.

    One that covers fewer than two parts, falls outside them, covers the whole word,
    repeats another or partly overlaps one listed before it is dropped: drawn, it
    would wire a part into two places.
    """
    kept: list[Combination] = []
    for c in combinations:
        if not 0 <= c.first < c.last < n or c.last - c.first == n - 1:
            continue
        disjoint_or_nested = lambda k: (c.last < k.first or k.last < c.first or (c.first <= k.first and k.last <= c.last)
                                        or (k.first <= c.first and c.last <= k.last))
        if all(disjoint_or_nested(k) and (k.first, k.last) != (c.first, c.last) for k in kept):
            kept.append(c)
    return sorted(kept, key=lambda c: c.last - c.first)


def collect(answer: Analysis, words: list[WordRequest]) -> dict[str, WordAnalysis]:
    """The analyses of the words asked about, keyed by word.

    Entries for other words are dropped, and so is a word whose segments don't
    spell it (lighter models write "comprender" for the "compren" of
    incomprensible): left out, it is filled from Wiktionary in auto mode rather
    than shown cut wrong. Hyphens around a segment ("des-") are removed first.
    A word not in use (a coinage) keeps its parts but loses any history, and its
    confidence is low.
    """
    results = {}
    expected = {w.word for w in words}
    for analysis in answer.words:
        if analysis.word not in expected:
            continue
        for part in analysis.parts:
            part.segment = part.segment.strip().strip("-‐‑")
        joined = "".join(p.segment for p in analysis.parts).lower()
        if analysis.parts and joined != analysis.word.lower():
            log.warning("Dropped the analysis of %r: its segments spell %r", analysis.word, joined)
            continue
        if analysis.usage == "not_in_use" or not analysis.is_word:
            # A word nobody uses has no history and no sure reading, whatever the model said.
            analysis.is_word, analysis.usage = False, "not_in_use"
            analysis.history, analysis.confidence = [], "low"
            if not analysis.parts:
                analysis.literal_meaning = ""  # nothing to read literally ("not applicable")
        analysis.combinations = nested(analysis.combinations, len(analysis.parts))
        results[analysis.word] = analysis
    return results


class Etymologist:
    """Asks Claude for the breakdown of a list of words."""

    def __init__(
        self,
        client: anthropic.AsyncAnthropic,
        model: str,
        effort: str = "medium",
        max_tokens: int = 16000,
        fallbacks: bool = True,
    ) -> None:
        self._client = client
        self._model = model
        self._effort = effort
        self._max_tokens = max_tokens
        self._fallbacks = fallbacks

    async def analyze(self, words: list[WordRequest], ui: UiLang) -> dict[str, WordAnalysis]:
        """The analysis of each word, keyed by the word as given."""
        extra: dict = {}
        if self._fallbacks:
            # On a declined request, the API retries on Anthropic's recommended
            # fallback model inside the same call.
            extra = {"betas": ["server-side-fallback-2026-07-01"], "fallbacks": "default"}
        try:
            response = await self._client.beta.messages.parse(
                model=self._model,
                max_tokens=self._max_tokens,
                system=SYSTEM_PROMPT,
                messages=[{"role": "user", "content": build_prompt(words, ui)}],
                thinking={"type": "adaptive"},
                output_config={"effort": self._effort},
                output_format=Analysis,
                **extra,
            )
        except anthropic.RateLimitError as exc:
            log.warning("Claude rate limit: %s", exc)
            raise EtymologyError("busy") from exc
        except anthropic.APIConnectionError as exc:
            log.warning("Claude unreachable: %s", exc)
            raise EtymologyError("unavailable") from exc
        except anthropic.APIStatusError as exc:
            log.error("Claude API error %s: %s", exc.status_code, exc.message)
            raise EtymologyError("unavailable") from exc
        except ValidationError as exc:
            # parse() validates the JSON itself: a cut-off answer (max_tokens) or a
            # refusal with partial text fails here.
            log.error("Claude answer did not match the schema: %s", exc.errors()[:3])
            raise EtymologyError("incomplete") from exc
        except anthropic.AnthropicError as exc:
            log.error("Claude client error: %s", exc)
            raise EtymologyError("unavailable") from exc
        except TypeError as exc:
            # The SDK raises TypeError ("Could not resolve authentication method")
            # when it finds no API key and no `ant auth login` profile. Any other
            # TypeError is a bug (e.g. an argument the SDK no longer accepts).
            if "authentication method" not in str(exc):
                raise
            log.error("Claude has no credentials: %s", exc)
            raise EtymologyError("unavailable") from exc

        if response.stop_reason == "refusal":
            log.info("Claude declined: %s", response.stop_details)
            raise EtymologyError("refused")
        if response.stop_reason == "max_tokens" or response.parsed_output is None:
            log.error("Claude answer incomplete (stop_reason=%s)", response.stop_reason)
            raise EtymologyError("incomplete")

        return collect(response.parsed_output, words)
