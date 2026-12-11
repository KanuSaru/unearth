"""Reading Wiktionary's etymology templates without a language model.

Wiktionary writes etymologies with templates: {{inh|es|la|currere}} ("inherited
from Latin currere"), {{af|en|bio-|degradable}} (the word's parts), the compact
{{ety|es|:lbor|la:praesidēns<t:presiding over>|:af<surf>|presidir|-ente}}, and on
Spanish Wiktionary {{etimología|la|praesidens}}. This module parses them into
data (``Term``, ``Step``, ``RawPart``) and renders a section as plain text.
"""

import re
import unicodedata
from dataclasses import dataclass, field

# --- Language names ----------------------------------------------------------
# Wiktionary language codes that turn up in English and Spanish etymologies,
# named in English and in Spanish. An unknown code is shown as it is.
LANGUAGES: dict[str, tuple[str, str]] = {
    "en": ("English", "inglés"),
    "enm": ("Middle English", "inglés medio"),
    "ang": ("Old English", "inglés antiguo"),
    "es": ("Spanish", "español"),
    "osp": ("Old Spanish", "español antiguo"),
    "la": ("Latin", "latín"),
    "la-cla": ("Classical Latin", "latín clásico"),
    "la-lat": ("Late Latin", "latín tardío"),
    "la-vul": ("Vulgar Latin", "latín vulgar"),
    "la-med": ("Medieval Latin", "latín medieval"),
    "la-ecc": ("Ecclesiastical Latin", "latín eclesiástico"),
    "la-new": ("New Latin", "latín moderno"),
    "grc": ("Ancient Greek", "griego antiguo"),
    "gkm": ("Byzantine Greek", "griego bizantino"),
    "el": ("Greek", "griego"),
    "fr": ("French", "francés"),
    "fro": ("Old French", "francés antiguo"),
    "frm": ("Middle French", "francés medio"),
    "xno": ("Anglo-Norman", "anglonormando"),
    "it": ("Italian", "italiano"),
    "pt": ("Portuguese", "portugués"),
    "ca": ("Catalan", "catalán"),
    "gl": ("Galician", "gallego"),
    "oc": ("Occitan", "occitano"),
    "pro": ("Old Occitan", "occitano antiguo"),
    "de": ("German", "alemán"),
    "goh": ("Old High German", "alto alemán antiguo"),
    "gmh": ("Middle High German", "alto alemán medio"),
    "nl": ("Dutch", "neerlandés"),
    "dum": ("Middle Dutch", "neerlandés medio"),
    "non": ("Old Norse", "nórdico antiguo"),
    "got": ("Gothic", "gótico"),
    "frk": ("Frankish", "fráncico"),
    "gem-pro": ("Proto-Germanic", "protogermánico"),
    "gmw-pro": ("Proto-West Germanic", "protogermánico occidental"),
    "ine-pro": ("Proto-Indo-European", "protoindoeuropeo"),
    "ine": ("Proto-Indo-European", "protoindoeuropeo"),
    "itc-pro": ("Proto-Italic", "protoitálico"),
    "cel-pro": ("Proto-Celtic", "protocelta"),
    "sla-pro": ("Proto-Slavic", "protoeslavo"),
    "ar": ("Arabic", "árabe"),
    "xaa": ("Andalusian Arabic", "árabe andalusí"),
    "he": ("Hebrew", "hebreo"),
    "fa": ("Persian", "persa"),
    "sa": ("Sanskrit", "sánscrito"),
    "nah": ("Nahuatl", "náhuatl"),
    "nci": ("Classical Nahuatl", "náhuatl clásico"),
    "qu": ("Quechua", "quechua"),
    "tnq": ("Taino", "taíno"),
    "eu": ("Basque", "vasco"),
    "ja": ("Japanese", "japonés"),
    "zh": ("Chinese", "chino"),
    "tr": ("Turkish", "turco"),
    "ota": ("Ottoman Turkish", "turco otomano"),
    "ru": ("Russian", "ruso"),
    "ga": ("Irish", "irlandés"),
    "cy": ("Welsh", "galés"),
}

# Classical sources: a part's origin is the first of these in its chain (Latin
# -itās for English -ity, rather than Middle English -ite).
CLASSICAL = {"la", "la-cla", "la-lat", "la-vul", "la-med", "la-ecc", "la-new", "grc", "gkm"}


def language_name(code: str, lang: str) -> str:
    """The language called ``code``, named in English (``lang="en"``) or Spanish."""
    names = LANGUAGES.get(code)
    if names is None:
        return code
    return names[0] if lang == "en" else names[1]


# --- Templates -----------------------------------------------------------------
@dataclass
class Template:
    """One {{...}} template: its name, positional and named arguments."""

    name: str
    args: list[str]
    named: dict[str, str]
    start: int
    end: int

    def get(self, index: int) -> str:
        return self.args[index] if index < len(self.args) else ""


NAMED_ARG_RE = re.compile(r"^\s*([\w\- ]+?)\s*=(.*)$", re.S)


def _split_args(body: str) -> list[str]:
    """Splits a template's body on the pipes that are not inside nested {{ }} or [[ ]]."""
    out, depth, start, i = [], 0, 0, 0
    while i < len(body):
        pair = body[i : i + 2]
        if pair in ("{{", "[["):
            depth += 1
            i += 2
            continue
        if pair in ("}}", "]]"):
            depth -= 1
            i += 2
            continue
        if body[i] == "|" and depth == 0:
            out.append(body[start:i])
            start = i + 1
        i += 1
    out.append(body[start:])
    return out


def find_templates(text: str) -> list[Template]:
    """The top-level templates of ``text``, in order. An unclosed one ends the search."""
    found = []
    i = 0
    while True:
        start = text.find("{{", i)
        if start < 0:
            return found
        depth, j = 0, start
        while j < len(text):
            if text.startswith("{{", j):
                depth += 1
                j += 2
            elif text.startswith("}}", j):
                depth -= 1
                j += 2
                if depth == 0:
                    break
            else:
                j += 1
        if depth != 0:
            return found
        pieces = _split_args(text[start + 2 : j - 2])
        args, named = [], {}
        for piece in pieces[1:]:
            match = NAMED_ARG_RE.match(piece)
            if match and "<" not in match.group(1) and ":" not in match.group(1):
                named[match.group(1).strip()] = match.group(2).strip()
            else:
                args.append(piece.strip())
        found.append(Template(pieces[0].strip(), args, named, start, j))
        i = j


# --- Terms: "la:praesidēns<t:presiding over><alt:praesidentem>" ------------------
@dataclass
class Term:
    lang: str | None
    form: str
    mods: dict[str, str] = field(default_factory=dict)


TERM_LANG_RE = re.compile(r"^([a-z]{2,3}(?:-[a-z]{2,3})*):(?!/)")
LANG_CODE_RE = re.compile(r"^[a-z]{2,3}(?:-[a-z]{2,3})*$")


def parse_modifiers(text: str) -> dict[str, str]:
    """Inline modifiers such as <t:life><alt:currere>; values may nest further <...>."""
    mods: dict[str, str] = {}
    depth, start = 0, 0
    for i, ch in enumerate(text):
        if ch == "<":
            if depth == 0:
                start = i + 1
            depth += 1
        elif ch == ">" and depth:
            depth -= 1
            if depth == 0:
                key, _, value = text[start:i].partition(":")
                mods[key.strip()] = value.strip()
    return mods


def parse_term(raw: str) -> Term:
    """A term of the compact syntax: an optional ``lang:`` prefix, the form, then modifiers."""
    raw = raw.strip()
    cut = raw.find("<")
    head, mods = (raw, {}) if cut < 0 else (raw[:cut], parse_modifiers(raw[cut:]))
    match = TERM_LANG_RE.match(head)
    if match:
        return Term(match.group(1), head[match.end() :].strip(), mods)
    return Term(None, head.strip(), mods)


@dataclass
class Step:
    """One stage of a word's history: a form in a language, and what it meant."""

    lang: str
    form: str
    gloss: str = ""


@dataclass
class RawPart:
    """A part of the word as a template gives it, hyphens included (bio-, -ente)."""

    form: str
    gloss: str = ""

    @property
    def kind(self) -> str:
        if self.form.startswith("-") and self.form.endswith("-") and len(self.form) > 2:
            return "interfix"
        if self.form.endswith("-"):
            return "prefix"
        if self.form.startswith("-"):
            return "suffix"
        return "root"

    @property
    def bare(self) -> str:
        return self.form.strip("-")


# Relations that name an earlier form of the word (a step of its history) ...
CHAIN = {
    "inh", "der", "bor", "lbor", "slbor", "obor", "ubor", "uder", "cal", "calque", "pcal", "psm", "sl",
    "inh-lite", "der-lite", "bor-lite", "inherited", "derived", "borrowed", "learned borrowing",
}
# ... and those that give its parts.
PARTS = {"af", "affix", "surf", "surface analysis", "com", "compound", "confix", "pre", "prefix", "suf", "suffix"}
# Spanish Wiktionary's {{etimología|...}}: a keyword instead of a language code.
ES_PARTS = {"prefijo", "sufijo", "compuesto", "confijo"}
# Words after which the prose offers alternatives, not the word's history:
# "probably imitative...; also could have originated from {{der|es|la|minimus}}".
HEDGE_RE = re.compile(
    r"\b(probabl|possibl|perhaps|maybe|alternativ|also could|or from|uncertain|compare|probablemente|"
    r"posiblemente|quizás?|tal vez|o bien|compárese)",
    re.I,
)
ES_KEYWORDS = ES_PARTS | {
    "incierta", "onomatopeya", "onomatopéyica", "expresiva", "epónimo", "acrónimo", "sigla", "retroformación",
    "regresiva", "contracción",
}


def _gloss(term: Term, template: Template | None = None, index: int | None = None) -> str:
    gloss = term.mods.get("t") or term.mods.get("gloss") or ""
    if not gloss and template is not None:
        if index is None:
            gloss = template.named.get("t") or template.named.get("gloss") or ""
        else:
            gloss = template.named.get(f"t{index}") or template.named.get(f"gloss{index}") or ""
    return clean(gloss)


def _hyphenate(forms: list[str], kind: str) -> list[str]:
    """Adds the hyphens that {{prefix}}, {{suffix}} and {{confix}} leave implicit:
    {{prefix|en|un|believable}} is un- + believable, {{suffix|en|immortal|ity}}
    immortal + -ity, {{confix|es|bio|logía}} bio- + -logía."""
    out = list(forms)
    n = len(out)
    if n < 2:
        return out
    prefixes: list[int] = []
    suffixes: list[int] = []
    if kind in ("pre", "prefix"):
        prefixes = list(range(n - 1))
    elif kind in ("suf", "suffix"):
        suffixes = list(range(1, n))
    elif kind == "confix":
        prefixes, suffixes = [0], [n - 1]
    for i in prefixes:
        if out[i] and not out[i].endswith("-"):
            out[i] += "-"
    for i in suffixes:
        if out[i] and not out[i].startswith("-"):
            out[i] = "-" + out[i]
    return out


def _part_args(template: Template) -> tuple[str, list[str]]:
    """The language and part arguments of a parts template ({{surf|+af|en|...}} included)."""
    args = list(template.args)
    while args and args[0].startswith("+"):
        args = args[1:]
    return (args[0] if args else ""), args[1:]


def ety_groups(template: Template) -> list[tuple[Term, list[Term]]]:
    """The relation groups of {{ety}} / {{etymon}}: (":lbor" key, its terms), in order."""
    groups: list[tuple[Term, list[Term]]] = []
    for arg in template.args[1:]:
        if arg.startswith(":"):
            groups.append((parse_term(arg[1:]), []))
        elif groups and arg:
            groups[-1][1].append(parse_term(arg))
    return groups


def _nested_steps(value: str) -> list[Step]:
    """The chain inside an <ety:...> modifier, e.g. ``inh<la:currō<alt:currere>>``."""
    cut = value.find("<")
    end = value.rfind(">")
    if cut < 0 or end <= cut:
        return []
    term = parse_term(value[cut + 1 : end])
    if not term.lang or not term.form:
        return []
    steps = [Step(term.lang, term.form, _gloss(term))]
    if "ety" in term.mods:
        steps += _nested_steps(term.mods["ety"])
    return steps


def steps_and_parts(text: str, lang: str, site: str) -> tuple[list[Step], list[RawPart]]:
    """The history (newest form first) and the parts that an etymology section gives.

    Only templates about a word of ``lang`` count: {{suffix|grc|βίος|λογία}}
    describes the Greek word, not the English one.
    """
    steps: list[Step] = []
    parts: list[RawPart] = []

    def add_parts(forms: list[str], glosses: list[str]) -> None:
        if not parts:
            parts.extend(RawPart(f, g) for f, g in zip(forms, glosses) if f and f != "-")

    hedged = False  # the prose has moved on to alternatives: no more steps from it
    last = 0  # end of the previous template that gave a step
    for t in find_templates(text):
        name = t.name.lower()
        base = name.rstrip("+")
        is_step = (base in CHAIN and t.get(0) == lang) or (name in ("etimología", "etim") and site.startswith("es."))
        if is_step and HEDGE_RE.search(_outside_parentheses(text[last : t.start])):
            hedged = True
        if is_step or name in ("ety", "etymon"):
            last = t.end
        if name in ("ety", "etymon") and t.get(0) == lang:
            for key, terms in ety_groups(t):
                relation = key.form.lower()
                if relation in CHAIN and terms and terms[0].lang and terms[0].form not in ("", "-"):
                    first = terms[0]
                    steps.append(Step(first.lang, first.form, _gloss(first)))
                    if "ety" in first.mods:
                        steps += _nested_steps(first.mods["ety"])
                elif relation in PARTS:
                    forms = _hyphenate([term.form for term in terms if not term.lang], relation)
                    add_parts(forms, [_gloss(term) for term in terms if not term.lang])
        elif base in CHAIN and t.get(0) == lang and not hedged:
            term = parse_term(t.get(2))
            if t.get(1) and term.form not in ("", "-"):
                steps.append(Step(t.get(1), term.form, _gloss(term, t) or clean(t.get(4))))
        elif name in PARTS:
            part_lang, args = _part_args(t)
            if part_lang == lang and args:
                terms = [parse_term(a) for a in args]
                forms = _hyphenate([term.form for term in terms], name)
                add_parts(forms, [_gloss(term, t, i + 1) for i, term in enumerate(terms)])
        elif name in ("etimología", "etim") and site.startswith("es."):
            first = t.get(0).lower()
            if first in ES_PARTS:
                kind = {"prefijo": "prefix", "sufijo": "suffix", "confijo": "confix"}.get(first, "compound")
                add_parts(_hyphenate([a for a in t.args[1:] if a], kind), [""] * (len(t.args) - 1))
            elif not hedged and first not in ES_KEYWORDS and LANG_CODE_RE.match(first) and t.get(1) not in ("", "-"):
                form = t.named.get("diacrítico") or t.named.get("alt") or t.get(1)
                gloss = t.named.get("glosa") or t.named.get("sig") or ("" if LANG_CODE_RE.match(t.get(2)) else t.get(2))
                steps.append(Step(first, clean(form), clean(gloss)))

    unique: list[Step] = []
    seen = set()
    for step in steps:
        key = (step.lang, fold(step.form))
        if key not in seen:
            seen.add(key)
            unique.append(step)
    return unique, parts


def _outside_parentheses(text: str) -> str:
    """The text without its closed (...) asides: "(compare {{cog|it|x}})" is no hedge
    on the chain, while an aside still open before a step ("(possibly from") is."""
    previous = None
    while previous != text:
        previous, text = text, re.sub(r"\([^()]*\)", "", text)
    return text


def origin_step(steps: list[Step]) -> Step | None:
    """The form a word or part is said to come from: the first classical (Latin or Greek)
    attested step, else the first classical one, else the most recent source."""
    classical = [s for s in steps if s.lang in CLASSICAL]
    attested = [s for s in classical if not s.form.startswith("*")]
    return (attested or classical or steps or [None])[0]


def fold(text: str) -> str:
    """Lowercase without diacritics, to compare praesidēns with praesidens."""
    decomposed = unicodedata.normalize("NFD", text.lower())
    return "".join(c for c in decomposed if not unicodedata.combining(c))


# --- Rendering a section as plain text --------------------------------------------
VERBS = {
    "inh": "Inherited from", "bor": "Borrowed from", "lbor": "Learned borrowing from",
    "slbor": "Semi-learned borrowing from", "obor": "Orthographic borrowing from", "ubor": "Unadapted borrowing from",
    "cal": "Calque of", "calque": "Calque of", "pcal": "Partial calque of", "psm": "Phono-semantic matching of",
    "sl": "Semantic loan from",
}
ALWAYS_VERB = {"lbor", "slbor", "obor", "ubor", "cal", "calque", "pcal", "psm", "sl"}  # these show their verb by default
ES_KEYWORD_TEXT = {
    "incierta": "de origen incierto", "onomatopeya": "onomatopeya", "onomatopéyica": "onomatopeya",
    "expresiva": "de origen expresivo", "retroformación": "por retroformación", "regresiva": "por derivación regresiva",
}
DROP = re.compile(r"'''?|<[^>]+>")


def _quote(gloss: str, site_lang: str) -> str:
    if not gloss:
        return ""
    return f" («{gloss}»)" if site_lang == "es" else f" (“{gloss}”)"


def _join_parts(forms: list[str]) -> str:
    return " + ".join(f for f in forms if f)


def _render_ety(t: Template, site_lang: str) -> str:
    pieces = []
    for key, terms in ety_groups(t):
        relation = key.form.lower()
        if relation in CHAIN and terms and terms[0].lang:
            first = terms[0]
            verb = VERBS.get(relation, "From")
            text = f"{verb} {language_name(first.lang, site_lang)} {first.form}{_quote(_gloss(first), site_lang)}"
            for step in _nested_steps(first.mods.get("ety", "")):
                text += f", from {language_name(step.lang, site_lang)} {step.form}{_quote(step.gloss, site_lang)}"
            pieces.append(text)
        elif relation in PARTS:
            joined = _join_parts(_hyphenate([x.form for x in terms if not x.lang], relation))
            surface = relation in ("surf", "surface analysis") or "surf" in key.mods
            pieces.append(("by surface analysis, " if surface and pieces else "By surface analysis, " if surface else "") + joined)
    return ", ".join(pieces)


def _render(t: Template, site_lang: str) -> str:
    """One template as text; templates that carry no etymology render as nothing."""
    name = t.name.lower()
    base = name.rstrip("+")
    named = t.named
    if name in ("ety", "etymon"):
        return _render_ety(t, site_lang) if named.get("text") else ""
    if base in CHAIN:
        term = parse_term(t.get(2))
        if term.form in ("", "-"):
            return language_name(t.get(1), site_lang)
        display = named.get("alt") or t.get(3) or term.form
        verb = VERBS.get(base, "")
        show_verb = (name.endswith("+") or base in ALWAYS_VERB) and not named.get("notext")
        text = f"{language_name(t.get(1), site_lang)} {clean(display)}{_quote(_gloss(term, t) or clean(t.get(4)), site_lang)}"
        return f"{verb} {text}" if show_verb and verb else text
    if name in ("m", "mention", "l", "link", "ll", "m-lite", "l-lite", "m+", "l+"):
        term = parse_term(t.get(1))
        if site_lang == "es":
            # Spanish Wiktionary: {{l+|la|-ire|-īre}} (third argument: the spelling shown)
            # but {{l+|grc|δῆμος|tr=demos|pueblo}} (third argument: a gloss).
            third = t.get(2)
            spelled = bool(third) and (not term.form or fold(third)[:2] == fold(term.form)[:2])
            display = clean(named.get("diacrítico") or named.get("alt") or (third if spelled else "") or term.form)
            gloss = clean(named.get("glosa") or named.get("sig") or ("" if spelled else third) or t.get(3))
            translit = clean(named.get("tr", ""))
            extras = [x for x in (translit, f"«{gloss}»" if gloss else "") if x]
            return f"{display} ({', '.join(extras)})" if extras else display
        display = clean(named.get("alt") or t.get(2) or term.form)
        text = f"{display}{_quote(_gloss(term, t) or clean(t.get(3)), site_lang)}"
        return f"{language_name(t.get(0), site_lang)} {text}" if name.endswith("+") else text
    if name in ("cog", "cognate", "noncog", "nc"):
        return f"{language_name(t.get(0), site_lang)} {clean(t.get(1))}"
    if name in PARTS:
        _, args = _part_args(t)
        joined = _join_parts(_hyphenate([parse_term(a).form for a in args], name))
        return f"By surface analysis, {joined}" if name in ("surf", "surface analysis") else joined
    if name == "doublet":
        return "Doublet of " + " and ".join(clean(a) for a in t.args[1:] if a)
    if name in ("w", "wikipedia"):
        return clean(t.get(1) or t.get(0))
    if name in ("gl", "gloss", "q", "qualifier", "qual", "i", "qf"):
        inner = clean(", ".join(a for a in t.args if a))
        return f"({inner})" if inner else ""
    if name == "lang":
        return clean(t.get(1))
    if name in ("non-gloss", "non-gloss definition", "ngd", "n-g"):
        return clean(t.get(0))
    if name == "adjetivo de sustantivo":
        return f"Perteneciente o relativo {t.get(1) or 'a'} {clean(t.get(0))}"
    if name == "sustantivo de verbo":
        return f"Acción o efecto de {clean(t.get(0))}"
    if name == "sustantivo de adjetivo":
        return f"Cualidad de {clean(t.get(0))}"
    # Spanish Wiktionary
    if name in ("etimología", "etim"):
        # {{etimología}} opens a sentence, {{etim}} continues one ("y este del latín sedere").
        first = t.get(0).lower()
        text = ""
        if first == "prefijo":
            text = f"del prefijo {t.get(1).rstrip('-')}- y {t.get(2)}"
        elif first == "sufijo":
            text = f"de {t.get(1)} y el sufijo -{t.get(2).lstrip('-')}"
        elif first in ("compuesto", "confijo"):
            text = "compuesto de " + " y ".join(a for a in t.args[1:] if a)
        elif first in ES_KEYWORD_TEXT:
            text = ES_KEYWORD_TEXT[first]
        elif LANG_CODE_RE.match(first) and t.get(1):
            form = clean(named.get("diacrítico") or named.get("alt") or t.get(1))
            gloss = named.get("glosa") or named.get("sig") or ("" if LANG_CODE_RE.match(t.get(2)) else t.get(2))
            text = f"del {language_name(first, 'es')} {form}{_quote(clean(gloss), 'es')}"
        return text[:1].upper() + text[1:] if name == "etimología" else text
    if name == "plm":
        text = clean(t.get(0))
        return text[:1].upper() + text[1:]
    if name == "año de documentación" and t.get(0):
        return f"Documentado desde {t.get(0)}."
    return ""


def render(text: str, site_lang: str) -> str:
    """Wikitext as plain text: known templates rendered, others dropped, markup removed."""
    out, last = [], 0
    for t in find_templates(text):
        out.append(text[last : t.start])
        out.append(_render(t, site_lang))
        last = t.end
    rest = text[last:]
    unclosed = rest.find("{{")  # a template cut off (by the excerpt's length limit): drop it
    out.append(rest if unclosed < 0 else rest[:unclosed])
    return tidy("".join(out))


def clean(text: str) -> str:
    """A template argument as plain text (it may hold templates of its own)."""
    return render(text, "en") if "{{" in text else tidy(text)


def tidy(text: str) -> str:
    text = DROP.sub("", text)
    text = re.sub(r"\(\s*\)", "", text)
    text = re.sub(r"\s+", " ", text)
    text = re.sub(r"\s+([,.;:])", r"\1", text)
    text = re.sub(r"([,;:])(?=[.,;:])", "", text)
    text = re.sub(r"\.{2,}", ".", text)
    return text.strip().lstrip(".,;: ").strip()
