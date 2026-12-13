"""The etymological breakdown read from Wiktionary alone, without Claude.

It fills the same ``WordAnalysis`` as Claude does, from the templates of the
Wiktionary entries (see ``app.wikitemplates``):

- parts: from {{af}}, {{suffix}}, {{ety|...|:af|...}} or {{etimología|prefijo|...}},
  cut so that they spell the word; the origin and meaning of each part come from
  its own page (bio- → Ancient Greek βίος, "life");
- history: the chain of {{inh}}, {{der}}, {{bor}}... templates, oldest first;
- definition and explanation: the entry's first definition and its etymology
  section, as plain text in the language of the Wiktionary they come from.

There is no literal reading in prose and no explanation of how the meaning
changed: that is what Claude adds. Everything shown is in the sources.
"""

import re
from dataclasses import dataclass

from app.etymology import Part, Step, UiLang, WordAnalysis, WordRequest
from app.text import Lang
from app.wikitemplates import RawPart, find_templates, language_name, origin_step, render, steps_and_parts
from app.wikitemplates import Step as RawStep
from app.wiktionary import EN_SITE, ES_SITE, Entry, Wiktionary

MAX_HISTORY = 6  # steps shown, the modern word included
SHORT_SENSE = 30  # a definition this short can stand in a literal reading
MIN_STEM = 3  # letters an inflected form must share with its lemma to be cut against it

NOTES = {
    "es": {
        "single": "Wiktionary no divide esta palabra en partes; se muestra como una sola raíz.",
        "unaligned": "Wiktionary la analiza como {parts}, pero esas partes no coinciden letra a letra con la palabra.",
        "ending": "terminación flexiva",
        "form": "Es una forma de «{lemma}»; Wiktionary da su origen en la entrada de esa palabra.",
    },
    "en": {
        "single": "Wiktionary does not split this word into parts; it is shown as a single root.",
        "unaligned": "Wiktionary analyses it as {parts}, but those parts don't match the word letter by letter.",
        "ending": "inflectional ending",
        "form": "A form of “{lemma}”; Wiktionary gives its origin under that word.",
    },
}


@dataclass
class Sketch:
    """What one Wiktionary entry says about the etymology of a word or part."""

    site: str
    steps: list[RawStep]  # newest form first
    parts: list[RawPart]
    text: str  # the etymology section as plain text
    definitions: list[str]
    informal: bool = False  # the first definition is labelled slang, colloquial...


# Definition templates that only point at another word ({{alternative form of|en|phil-}},
# {{variante anticuada|-iente}}): no meaning to show.
POINTER_RE = re.compile(r"( of|^variante.*|^forma .*|^alt form|^alt sp|^alt-sp)$", re.I)
LABELS = {"lb", "lbl", "label", "sid", "senseid", "csem", "uso", "q", "qualifier"}
# Labels that make a sense informal: {{lb|es|Spain|colloquial}}, {{lb|en|slang|originally|AAVE}}.
INFORMAL = {"slang", "colloquial", "informal", "familiar", "vulgar", "internet slang", "text messaging",
            "coloquial", "jerga", "jergal", "lunfardo", "argot"}
# "Elemento compositivo sufijado que significa ciencia de..." → "ciencia de..."
AFFIX_DEFINITION_RE = re.compile(r"^elemento compositivo (?:\w+ )?que (?:significa|indica) ", re.I)


def _is_pointer(line: str) -> bool:
    """Whether a definition line is only a "form of" another word: the first template
    that is not a label points elsewhere, and only labels come before it."""
    for t in find_templates(line):
        if t.name.lower() in LABELS:
            continue
        before = line[: t.start]
        for label in reversed(find_templates(before)):
            before = before[: label.start] + before[label.end :]
        return before.strip() == "" and bool(POINTER_RE.search(t.name.strip()))
    return False


def _informal(line: str) -> bool:
    """Whether a definition line carries a label such as slang or colloquial."""
    return any(
        t.name.strip().lower() in LABELS and any(a.strip().lower() in INFORMAL for a in t.args)
        for t in find_templates(line)
    )


def _site_lang(site: str) -> Lang:
    return "es" if site == ES_SITE else "en"


def _sections(entry: Entry) -> tuple[list[str], list[str]]:
    """The first etymology section's lines and the top-level definition lines."""
    etymology: list[str] = []
    definitions: list[str] = []
    state = "start"
    for line in entry.text.splitlines():
        if line.startswith("## "):
            heading = line[3:].strip().lower()
            if heading.startswith(("etymology", "etimolog")):
                state = "etym" if state == "start" else "done-etym"
            elif state == "etym":
                state = "done-etym"
            continue
        if state == "etym":
            etymology.append(line)
        if entry.site == EN_SITE and line.startswith("# "):
            definitions.append(line[2:])
        elif entry.site == ES_SITE and line.startswith(";"):
            # ";1: text", ";2 {{csem|política}}: text"
            definitions.append(re.sub(r"^;\s*\d*\s*:?\s*", "", line))
    return etymology, definitions


def sketch(entry: Entry | None, lang: Lang) -> Sketch | None:
    """The etymology data of an entry, or None without one."""
    if entry is None:
        return None
    etymology, raw_definitions = _sections(entry)
    site_lang = _site_lang(entry.site)
    text = "\n".join(etymology)
    steps, parts = steps_and_parts(text, lang, entry.site)
    senses = [x for x in raw_definitions if not _is_pointer(x)]
    definitions = [d for d in (render(x, site_lang) for x in senses) if d]
    prose = " ".join(p for p in (render(line, site_lang) for line in etymology) if p)
    return Sketch(entry.site, steps, parts, prose, definitions, informal=bool(senses) and _informal(senses[0]))


def _short(text: str, limit: int = 60) -> str:
    """The first clause of a definition, as a part's meaning: "having a feeling of..."."""
    text = AFFIX_DEFINITION_RE.sub("", text.split(";")[0].strip().rstrip("."))
    if text[:1].isupper() and not text[1:2].isupper():  # "A person who..." but not "US politics"
        text = text[0].lower() + text[1:]
    return text if len(text) <= limit else text[:limit].rsplit(" ", 1)[0] + "…"


def align(target: str, parts: list[RawPart]) -> list[str] | None:
    """The segment of ``target`` each part covers, or None when they don't spell it.

    Prefixes are matched from the left and suffixes from the right; whatever
    lies between goes to the roots, so presidir + -ente gives presid + ente.
    """
    word = target.lower()
    segments: list[str | None] = [None] * len(parts)
    left, right = 0, len(word)
    i, j = 0, len(parts) - 1
    while i <= j and parts[i].kind == "prefix" and word.startswith(parts[i].bare.lower(), left) and parts[i].bare:
        segments[i] = word[left : left + len(parts[i].bare)]
        left += len(parts[i].bare)
        i += 1
    while (
        j >= i
        and parts[j].kind == "suffix"
        and parts[j].bare
        and right - len(parts[j].bare) >= left  # acro- + -onym must not share the o of "acronym"
        and word[:right].endswith(parts[j].bare.lower())
    ):
        right -= len(parts[j].bare)
        segments[j] = word[right : right + len(parts[j].bare)]
        j -= 1
    middle = word[left:right]
    rest = list(range(i, j + 1))
    if not rest:
        return None if middle else [s or "" for s in segments]
    for n, index in enumerate(rest):
        bare = parts[index].bare.lower()
        if parts[index].kind != "root" and not middle.startswith(bare):
            return None  # an affix that isn't where the word has it (in- written im-)
        if parts[index].kind != "root" or n < len(rest) - 1 and middle.startswith(bare):
            take = len(bare)
        elif n == len(rest) - 1:
            take = len(middle)
        else:  # a root changed at the joint (a dropped vowel): take what it shares
            take = next((k for k in range(min(len(bare), len(middle)), 0, -1) if middle.startswith(bare[:k])), 0)
        if take == 0:
            return None
        segments[index], middle = middle[:take], middle[take:]
    if middle:  # letters left over after a final affix
        return None
    return [s or "" for s in segments] if all(segments) else None


def _with_ending(word: str, lemma: str, pieces: list[tuple[str, str]]) -> list[tuple[str, str]] | None:
    """Segments of the lemma cut down to what an inflected form shares with it, plus the ending.

    ``pieces`` are (segment, part key) pairs spelling the lemma; correr + corriendo
    gives corr + iendo. None when they share fewer than MIN_STEM letters: an
    irregular form (puedo, of poder; fui, of ir) is not cut at all.
    """
    shared = 0
    while shared < min(len(word), len(lemma)) and word[shared] == lemma[shared]:
        shared += 1
    if shared < MIN_STEM:
        return None
    out, used = [], 0
    for segment, key in pieces:
        if used >= shared:
            break
        keep = segment[: shared - used]
        out.append((keep, key))
        used += len(keep)
    if word[shared:]:
        out.append((word[shared:], "ending"))
    return out


class WiktionaryAnalyst:
    """Builds each word's breakdown from its Wiktionary entries and its parts' pages."""

    def __init__(self, wiktionary: Wiktionary) -> None:
        self._wiktionary = wiktionary

    async def analyze(self, words: list[WordRequest], ui: UiLang) -> dict[str, WordAnalysis]:
        """The analysis of each word, keyed by the word as given. It never fails:
        a word Wiktionary knows nothing about gets an empty, unsourced card."""
        sketches = {w.word: self._word_sketches(w) for w in words}

        # The parts' own pages, in one request per site: English Wiktionary always,
        # Spanish Wiktionary for Spanish words read in Spanish.
        wanted: dict[str, set[tuple[str, Lang]]] = {EN_SITE: set(), ES_SITE: set()}
        for w in words:
            for part in self._parts(sketches[w.word]):
                wanted[EN_SITE].add((part.form, w.lang))
                if w.lang == "es" and ui == "es":
                    wanted[ES_SITE].add((part.form, "es"))
        pages: dict[tuple[str, str, Lang], Sketch | None] = {}
        for site, titles in wanted.items():
            if titles:
                entries = await self._wiktionary.entries(site, sorted(titles))
                for (title, lang), entry in entries.items():
                    pages[(site, title, lang)] = sketch(entry, lang)
        return {w.word: self._build(w, sketches[w.word], pages, ui) for w in words}

    @staticmethod
    def _word_sketches(w: WordRequest) -> list[Sketch]:
        out = [sketch(e, w.lang) for e in w.entries]
        return [s for s in out if s is not None]

    @staticmethod
    def _parts(sketches: list[Sketch]) -> list[RawPart]:
        return next((s.parts for s in sketches if s.parts), [])

    @staticmethod
    def _preferred(sketches: list[Sketch], w: WordRequest, ui: UiLang) -> list[Sketch]:
        """The sketches in reading order: Spanish Wiktionary first for a Spanish word read in Spanish."""
        if ui == "es" and w.lang == "es":
            return sorted(sketches, key=lambda s: s.site != ES_SITE)
        return sorted(sketches, key=lambda s: s.site != EN_SITE)

    def _build(self, w: WordRequest, sketches: list[Sketch], pages: dict, ui: UiLang) -> WordAnalysis:
        lemma = w.lemma or w.word
        if not sketches:
            return WordAnalysis(
                word=w.word, lemma=lemma, is_word=True, usage="standard", usage_note="", parts=[], combinations=[], literal_meaning="", definition="",
                explanation="", history=[], confidence="low", sourced=False, note="",
            )
        ordered = self._preferred(sketches, w, ui)
        notes = NOTES[ui]
        raw_parts = self._parts(sketches)
        # The longest chain makes the history; on a tie, English Wiktionary's.
        chain = max(sketches, key=lambda s: (len(s.steps), s.site == EN_SITE)).steps
        definition = next((s.definitions[0] for s in ordered if s.definitions), "")
        explanation = next((s.text for s in ordered if s.text), "")

        note = ""
        parts: list[Part] = []
        segments = align(lemma, raw_parts) if len(raw_parts) > 1 else None
        if raw_parts and len(raw_parts) > 1 and segments is None:
            note = notes["unaligned"].format(parts=" + ".join(p.form for p in raw_parts))
        if segments is None:
            # A single root: the whole word, from where its own chain says it comes from.
            root = RawPart(lemma)
            segments = [lemma]
            raw_parts = [root]
            if not note:
                note = notes["single"]
            built: dict[int | str, Part] = {0: self._root_part(lemma, w.lang, chain, definition, ui)}
            glosses: dict[int | str, str] = {}
        else:
            made = {i: self._part(p, w.lang, pages, ui) for i, p in enumerate(raw_parts)}
            built = {i: part for i, (part, _) in made.items()}
            glosses = {i: gloss for i, (_, gloss) in made.items()}

        pieces: list[tuple[str, int | str]] = list(zip(segments, range(len(raw_parts))))
        if w.word != lemma.lower():
            cut = _with_ending(w.word, lemma.lower(), pieces)
            if cut is None:
                # An irregular form (fui, of ir): shown whole, as a form of its lemma.
                # The lemma's origin is not the form's (fui is not from Latin īre).
                built["form"] = Part(segment=w.word, kind="root", origin_language=language_name(w.lang, ui),
                                     origin_form=lemma, meaning=_short(definition))
                cut = [(w.word, "form")]
                note = notes["form"].format(lemma=lemma)
            pieces = cut
        if note == notes["single"] and len(pieces) > 1:
            note = ""  # shown as root + ending, not as a single root
        for segment, key in pieces:
            if key == "ending":
                parts.append(Part(segment=segment, kind="ending", origin_language=language_name(w.lang, ui),
                                  origin_form=f"-{segment}", meaning=notes["ending"]))
            else:
                parts.append(built[key].model_copy(update={"segment": segment}))

        # The literal sense: the parts' short senses read together ("against + constitutional"),
        # a part without one standing for itself. Long definitions don't read well joined.
        senses = {k: glosses.get(k) or (p.meaning if len(p.meaning) <= SHORT_SENSE else "") for k, p in built.items()}
        stems = [senses.get(key) or segment for segment, key in pieces if key != "ending"]
        literal = " + ".join(stems) if len(stems) > 1 and any(senses.get(k) for _, k in pieces) else ""
        history = [Step(language=language_name(s.lang, ui), form=s.form, gloss=s.gloss) for s in reversed(chain[: MAX_HISTORY - 1])]
        if chain:
            history.append(Step(language=language_name(w.lang, ui), form=lemma, gloss=""))
        found_parts = bool(self._parts(sketches)) and not note
        confidence = "high" if found_parts and chain else "medium" if found_parts or chain else "low"
        return WordAnalysis(
            word=w.word, lemma=lemma, is_word=True, parts=parts, combinations=[], literal_meaning=literal,
            # Spanish Wiktionary's extract keeps no labels: either Wiktionary saying so is enough.
            usage="colloquial" if any(s.informal for s in sketches) else "standard", usage_note="",
            definition=definition, explanation=explanation, history=history, confidence=confidence,
            sourced=True, note=note,
        )

    @staticmethod
    def _root_part(lemma: str, lang: Lang, chain: list[RawStep], definition: str, ui: UiLang) -> Part:
        origin = origin_step(chain)
        if origin is None:
            return Part(segment=lemma, kind="root", origin_language=language_name(lang, ui), origin_form=lemma,
                        meaning=_short(definition))
        return Part(segment=lemma, kind="root", origin_language=language_name(origin.lang, ui), origin_form=origin.form,
                    meaning=origin.gloss or _short(definition))

    @staticmethod
    def _part(raw: RawPart, lang: Lang, pages: dict, ui: UiLang) -> tuple[Part, str]:
        """A part with its origin and meaning, and its gloss ("" without one).

        The gloss comes from the template or from the part's own page; in the
        reader's language first, so for a Spanish reader Spanish Wiktionary's
        glosses come before the English ones of the templates. Without a gloss,
        the meaning is the start of the part page's first definition.
        """
        sites = [ES_SITE, EN_SITE] if ui == "es" and lang == "es" else [EN_SITE, ES_SITE]
        found = [s for s in (pages.get((site, raw.form, lang)) for site in sites) if s is not None]
        origins = [origin_step(s.steps) for s in found]
        origin = next((o for o in origins if o), None)
        glosses: list[str] = []
        for s, o in zip(found, origins):
            if s.site == EN_SITE:
                glosses.append(raw.gloss)
            glosses.append(o.gloss if o else "")
        gloss = next((g for g in glosses + [raw.gloss] if g), "")
        definition = next((_short(s.definitions[0]) for s in found if s.definitions), "")
        part = Part(
            segment=raw.bare,
            kind=raw.kind,
            origin_language=language_name(origin.lang if origin else lang, ui),
            origin_form=origin.form if origin else raw.form,
            meaning=gloss or definition,
        )
        return part, gloss
