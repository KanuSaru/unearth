"""Correcting misspelt words before they are analysed.

A word Wiktionary has no real entry for is replaced by the word the user most
likely meant, found in this order:

1. the word its own page points to as the right spelling
   ({{misspelling of|en|unbelievable}}, {{grafía obsoleta|árbol}});
2. the same word with one accent or ñ added or removed (arbol → árbol,
   accion → acción), all variants checked in one batched request;
3. Wiktionary's fuzzy title search, for other typos (presidnete → presidente),
   keeping only titles one or two letters away.

A word whose language was guessed (the Detect option) and that only exists in
the other language than the reader's also tries step 2 in the reader's
language, but only as a suggestion: a Spanish reader typing "arbol" probably
means árbol, not the English name of a chili pepper, while "television" is
right as it is.

Capitalised words in mid-sentence (names: Pedro) skip step 3, so that a
name Wiktionary lacks isn't swapped for a word one letter away (perro).
"""

import re
from dataclasses import dataclass

from app.text import Lang
from app.wikitemplates import fold
from app.wiktionary import EN_SITE, ES_SITE, Entry, Lookup, Wiktionary

# Definition templates that say the page's spelling is wrong or outdated.
MISSPELLING_RE = re.compile(
    r"\{\{\s*(?:common misspelling of|misspelling of|obsolete spelling of|grafía incorrecta|grafía obsoleta|errata de)"
    r"\s*\|([^{}]*)\}\}",
    re.I,
)
ACCENTS = {"a": "á", "e": "é", "i": "í", "o": "ó", "u": "úü", "n": "ñ"}
MAX_SEARCHES = 3  # fuzzy searches per request: each is a request of its own


@dataclass(frozen=True)
class Correction:
    """The word to analyse instead of the one typed, and its language.

    ``sure`` False marks a suggestion: the typed word is a real word of the
    other language, so it is analysed as typed and the card offers this one.
    """

    word: str
    lang: Lang
    sure: bool = True


def misspelling_target(entry: Entry) -> str | None:
    """The right spelling when every definition of the entry only points to it."""
    marker = "# " if entry.site == EN_SITE else ";"
    lines = [line for line in entry.text.splitlines() if line.startswith(marker)]
    target = None
    for line in lines:
        match = MISSPELLING_RE.search(line)
        if not match:
            return None
        args = [a.strip() for a in match.group(1).split("|") if "=" not in a]
        if entry.site == EN_SITE:
            args = args[1:]  # English Wiktionary's templates start with the language code
        if target is None and args and args[0]:
            target = args[0]
    return target


def spelling_variants(word: str) -> list[str]:
    """The word with one accent (or ñ, ü) added, or with its accents removed and then one added."""
    bases = [word]
    plain = fold(word)
    if plain != word:
        bases.append(plain)
    out = [plain] if plain != word else []
    for base in bases:
        for i, letter in enumerate(base):
            for marked in ACCENTS.get(letter, ""):
                out.append(base[:i] + marked + base[i + 1 :])
    return [v for v in dict.fromkeys(out) if v != word]


def distance(a: str, b: str) -> int:
    """Letters to insert, delete, change or swap with the next one to turn ``a`` into
    ``b`` (optimal string alignment distance: "presidnete" is one swap from "presidente")."""
    rows = [list(range(len(b) + 1))]
    for i in range(1, len(a) + 1):
        row = [i] + [0] * len(b)
        for j in range(1, len(b) + 1):
            row[j] = min(rows[-1][j] + 1, row[j - 1] + 1, rows[-1][j - 1] + (a[i - 1] != b[j - 1]))
            if i > 1 and j > 1 and a[i - 1] == b[j - 2] and a[i - 2] == b[j - 1]:
                row[j] = min(row[j], rows[-2][j - 2] + 1)
        rows.append(row)
    return rows[-1][-1]


def close_enough(typed: str, title: str) -> bool:
    """Whether a search result is a plausible correction: one letter off in short words, two in longer ones."""
    if title == typed or title != title.lower() or " " in title:
        return False  # proper nouns and phrases are not what was typed
    allowed = 1 if len(typed) < 8 else 2
    return distance(fold(typed), fold(title)) <= allowed


class Speller:
    """Finds what each misspelt word was meant to be."""

    def __init__(self, wiktionary: Wiktionary, max_searches: int = MAX_SEARCHES) -> None:
        self._wiktionary = wiktionary
        self._max_searches = max_searches

    async def correct(
        self, lookups: dict[str, Lookup], lang: Lang | None, ui: Lang, names: frozenset[str] = frozenset()
    ) -> dict[str, Correction]:
        """The correction of each word that needs one, keyed by the word as typed.

        ``lang`` is the language the user chose or the text gave away; None
        means it was guessed word by word. ``names`` are the words only ever
        written capitalised in mid-sentence: never searched for near spellings.
        """
        found: dict[str, Correction] = {}
        missing: list[str] = []  # no real entry: any language the word may be in
        guessed: list[str] = []  # an entry, but only in the language the reader doesn't use
        for word, lookup in lookups.items():
            if not lookup.complete:
                continue  # Wiktionary failed: "no entry" may be wrong
            pointers = [misspelling_target(e) for e in lookup.entries]
            if lookup.entries and all(pointers):
                found[word] = Correction(pointers[0], lookup.lang)
            elif not lookup.entries:
                missing.append(word)
            elif lang is None and lookup.lang != ui:
                guessed.append(word)

        # Accents: every variant of every word, in one batched request.
        langs = {w: ([lang] if lang else [lookups[w].lang, "es" if lookups[w].lang == "en" else "en"]) for w in missing}
        langs.update({w: [ui] for w in guessed})
        variants = {w: spelling_variants(w) for w in langs}
        titles = [v for vs in variants.values() for v in vs]
        if titles:
            entries = await self._wiktionary.entries(EN_SITE, [(t, l) for w, vs in variants.items() for t in vs for l in langs[w]])
            for word, candidates in variants.items():
                best = self._best([(c, l, entries.get((c, l))) for c in candidates for l in langs[word]])
                if best:
                    found[word] = best if word in missing else Correction(best.word, best.lang, sure=False)

        # Other typos: Wiktionary's fuzzy search, for the words still missing.
        searched = [w for w in missing if w not in found and w not in names][: self._max_searches]
        site_of = {w: ES_SITE if lookups[w].lang == "es" else EN_SITE for w in searched}
        options: dict[str, list[str]] = {}
        for word in searched:
            results = await self._wiktionary.search(site_of[word], word) or []
            close = [t for t in results if close_enough(word, t)]
            options[word] = sorted(close, key=lambda t: distance(fold(word), fold(t)))
        # Each match is checked on the Wiktionary it was found in: es.wiktionary has
        # Spanish words that en.wiktionary lacks.
        for site in dict.fromkeys(site_of.values()):
            wanted = [(t, lookups[w].lang) for w, ts in options.items() if site_of[w] == site for t in ts]
            if not wanted:
                continue
            entries = await self._wiktionary.entries(site, wanted)
            for word, candidates in options.items():
                if site_of[word] != site:
                    continue
                best = self._best([(c, lookups[word].lang, entries.get((c, lookups[word].lang))) for c in candidates])
                if best:
                    found[word] = best
        return found

    @staticmethod
    def _best(candidates: list[tuple[str, Lang, Entry | None]]) -> Correction | None:
        """The first candidate with an entry, preferring words with an etymology of their own
        (último, a word, over ultimó, a form of ultimar)."""
        real = [(word, lang, entry) for word, lang, entry in candidates if entry is not None and not misspelling_target(entry)]
        real.sort(key=lambda c: not c[2].has_etymology)  # stable: keeps the order among equals
        return Correction(real[0][0], real[0][1]) if real else None
