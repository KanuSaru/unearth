"""Splitting the input into words and guessing its language."""

import re
import unicodedata
from dataclasses import dataclass
from typing import Literal

Lang = Literal["en", "es"]

# Letters, optionally joined by a hyphen or an apostrophe (well-being, don't).
WORD_RE = re.compile(r"[^\W\d_]+(?:[-'’][^\W\d_]+)*")

# Function words: shown in the sentence but not analysed, since their
# etymology says little about the sentence's meaning.
STOPWORDS: dict[str, frozenset[str]] = {
    "en": frozenset(
        """a an the and or but nor so yet if then than as at by for from in into of off on onto out over to up
        with without about above after before below between under is am are was were be been being do does did
        have has had i me my mine you your yours he him his she her hers it its we us our ours they them their
        theirs this that these those there here who whom whose which what when where why how not no all any
        some each very can could will would shall should may might must just also too""".split()
    ),
    "es": frozenset(
        """el la los las lo un una unos unas y e o u ni pero sino que si a al ante bajo con contra de del desde
        en entre hacia hasta para por según sin sobre tras es son era fue ser soy eres somos está están estoy
        ha han he has hemos había yo tú te ti me mi mis tu tus él ella ello ellos ellas nos nosotros vosotros
        os le les se su sus este esta estos estas ese esa esos esas aquel aquella esto eso como cuando donde
        quien quienes cual cuales muy más menos ya no sí también tan""".split()
    ),
}

SPANISH_LETTERS = set("áéíóúüñ¿¡")


@dataclass(frozen=True)
class Token:
    """A word of the input, and whether it gets an etymological analysis."""

    text: str
    analyzed: bool
    key: str  # lowercase form, used to look the analysis up


def normalize(word: str) -> str:
    """Lowercase NFC form, with the typographic apostrophe made plain."""
    return unicodedata.normalize("NFC", word).lower().replace("’", "'")


def tokenize(text: str, lang: Lang | None) -> list[Token]:
    """The words of ``text``; stopwords of ``lang`` (or of both languages) are not analysed."""
    stop = STOPWORDS[lang] if lang else STOPWORDS["en"] | STOPWORDS["es"]
    text = unicodedata.normalize("NFC", text)  # "acción" typed as a + combining accent is one word
    tokens = []
    for match in WORD_RE.finditer(text):
        word = match.group()
        key = normalize(word)
        # A lone word is always analysed, even "of" or "para".
        tokens.append(Token(text=word, analyzed=key not in stop, key=key))
    if len(tokens) == 1:
        tokens[0] = Token(text=tokens[0].text, analyzed=True, key=tokens[0].key)
    return tokens


def detect_language(text: str) -> Lang | None:
    """``"en"`` or ``"es"`` when the text gives it away, else None.

    Spanish-only letters decide at once; otherwise the stopwords of each
    language are counted. A single word usually returns None, and the caller
    then asks Wiktionary which languages have an entry for it.
    """
    lowered = normalize(text)
    if SPANISH_LETTERS & set(lowered):
        return "es"
    words = [m.group() for m in WORD_RE.finditer(lowered)]
    en = sum(w in STOPWORDS["en"] for w in words)
    es = sum(w in STOPWORDS["es"] for w in words)
    if en > es:
        return "en"
    if es > en:
        return "es"
    return None
