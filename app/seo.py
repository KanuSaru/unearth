"""What search engines and AI crawlers read.

Crawlers, AI ones in particular (GPTBot, ClaudeBot, PerplexityBot…), read the
HTML as served and don't run the page's script. So the server fills the page
in: the head (title, description, canonical address, language alternates,
Open Graph, JSON-LD), the interface text in the reader's language, the
landing tree of the name itself (unearth = un + earth), and for
/w/<words> a plain summary of each word's breakdown, which the script then
replaces with the interactive cards.

Also here: robots.txt, sitemap.xml, llms.txt, the OpenSearch description
and the web app manifest.
"""

import json
import re
from html import escape
from pathlib import Path
from typing import Literal
from urllib.parse import quote, urlencode

UiLang = Literal["en", "es"]
NAME = "Unearth"
TEMPLATE = (Path(__file__).parent / "static" / "index.html").read_text(encoding="utf-8")
PLACEHOLDER = re.compile(r"\{\{([a-z_:A-Z]+)\}\}")

# The interface text the server writes into the page (the script rewrites the
# same elements when the reader switches language; keep both in step with app.js).
TEXT: dict[UiLang, dict[str, str]] = {
    "es": {
        "title": "Unearth: etimología de palabras en español e inglés",
        "description": "Desentierra el origen de cualquier palabra en español o inglés: sus prefijos, raíces y sufijos, qué significaba cada parte y cómo llegó a su sentido actual. Gratis, con fuentes de Wiktionary.",
        "home": "Inicio", "interfaceLanguage": "Idioma de la interfaz", "wordLanguage": "Idioma de la palabra",
        "tagline": "Desentierra el sentido de las palabras a partir de su origen.",
        "inputLabel": "Palabra u oración", "placeholder": "Escribe una palabra u oración…", "analyze": "Analizar",
        "auto": "Detectar", "spanish": "Español", "english": "Inglés", "tryLabel": "Prueba:", "legend": "Leyenda",
        "footer": 'Etimologías de <a href="https://www.wiktionary.org/">Wiktionary</a> (<a href="https://creativecommons.org/licenses/by-sa/4.0/deed.es">CC BY-SA 4.0</a>), estructuradas con IA (Claude o Gemini) cuando está disponible. Para citar en un trabajo académico, verifica en un diccionario etimológico.',
        "wordTitle": "{word}: etimología y significado | Unearth",
        "parts": "Partes", "literal": "Sentido literal", "history": "Historia", "sources": "Fuentes",
        "from": "del", "prefix": "Prefijo", "root": "Raíz",
        "introLabel": "Qué significa unearth",
        "introPrefix": "deshacer, sacar de", "introRoot": "tierra, suelo", "introOldEnglish": "inglés antiguo",
        "introLiteral": "literalmente «sacar de la tierra»",
        "introDef": "Desenterrar; sacar a la luz lo que estaba oculto. Eso hace esta página con las palabras: desentierra sus raíces.",
        "dragHint": "Arrastra las piezas · doble clic para devolverlas a su sitio",
    },
    "en": {
        "title": "Unearth: the etymology of English and Spanish words",
        "description": "Unearth where any English or Spanish word comes from: its prefixes, roots and suffixes, what each part meant and how it came to mean what it means today. Free, sourced from Wiktionary.",
        "home": "Home", "interfaceLanguage": "Interface language", "wordLanguage": "Word language",
        "tagline": "Unearth what words mean from where they come from.",
        "inputLabel": "Word or sentence", "placeholder": "Type a word or a sentence…", "analyze": "Analyze",
        "auto": "Detect", "spanish": "Spanish", "english": "English", "tryLabel": "Try:", "legend": "Legend",
        "footer": 'Etymologies from <a href="https://www.wiktionary.org/">Wiktionary</a> (<a href="https://creativecommons.org/licenses/by-sa/4.0/">CC BY-SA 4.0</a>), structured with AI (Claude or Gemini) when available. Before citing in academic work, check an etymological dictionary.',
        "wordTitle": "{word}: etymology and meaning | Unearth",
        "parts": "Parts", "literal": "Literal sense", "history": "History", "sources": "Sources",
        "from": "from", "prefix": "Prefix", "root": "Root",
        "introLabel": "What unearth means",
        "introPrefix": "undo, take out of", "introRoot": "earth, ground", "introOldEnglish": "Old English",
        "introLiteral": "literally “take out of the earth”",
        "introDef": "To dig up; to bring to light what was hidden. That is what this page does with words: it digs up their roots.",
        "dragHint": "Drag the pieces · double-click to put one back",
    },
}

# Words worth a page of their own in the sitemap: a seed for crawlers.
SITEMAP_WORDS = [
    "unearth", "etymology", "philosophy", "democracy", "biology", "telephone", "television", "unbelievable",
    "happiness", "president", "hippopotamus", "astronaut", "sympathy", "manuscript", "deconstruct", "dinosaur",
    "anticonstitucional", "biodegradable", "presidente", "inmortalidad", "filosofía", "democracia", "biología",
    "teléfono", "desconfianza", "incomprensible", "corazón", "árbol", "etimología", "desenterrar", "geografía",
]


def pick_ui(requested: str | None, accept_language: str | None) -> UiLang:
    """The reader's language: ?ui=, else the browser's preference, else Spanish."""
    if requested in ("es", "en"):
        return requested  # type: ignore[return-value]
    for item in (accept_language or "").split(","):
        code = item.split(";")[0].strip().lower()[:2]
        if code in ("es", "en"):
            return code  # type: ignore[return-value]
    return "es"


def _address(base: str, path: str, **params: str | None) -> str:
    """An absolute address. ``?ui=es`` and ``?ui=en`` are the Spanish and English
    pages; the plain address follows the browser's language (hreflang x-default)."""
    query = urlencode({k: v for k, v in params.items() if v})
    return f"{base}{path}" + (f"?{query}" if query else "")


def _jsonld(data: dict) -> str:
    # "</" can't close the script element early: JSON allows "<\/".
    return '  <script type="application/ld+json">' + json.dumps(data, ensure_ascii=False).replace("</", "<\\/") + "</script>"


def _intro(ui: UiLang) -> str:
    """The landing tree: the name itself, cut and wired like any card (the script adds the wires)."""
    t = TEXT[ui]
    return f"""    <section class="intro" aria-label="{escape(t['introLabel'])}" data-i18n-aria="introLabel">
      <div class="tree wired">
        <h1 class="word" aria-label="Unearth" lang="en"><span class="seg" style="--k: var(--prefix); --kt: var(--prefix-text)">un</span><span class="seg" style="--k: var(--root); --kt: var(--root-text)">earth</span></h1>
        <ol class="glosses">
          <li class="gloss" style="--k: var(--prefix); --kt: var(--prefix-text); --i: 0"><span class="g-kind" data-i18n="prefix">{t['prefix']}</span><span class="g-form" lang="ang">un-</span><span class="g-lang" data-i18n="introOldEnglish">{t['introOldEnglish']}</span><span class="g-meaning" data-i18n="introPrefix">{escape(t['introPrefix'])}</span></li>
          <li class="gloss" style="--k: var(--root); --kt: var(--root-text); --i: 1"><span class="g-kind" data-i18n="root">{t['root']}</span><span class="g-form" lang="ang">eorþe</span><span class="g-lang" data-i18n="introOldEnglish">{t['introOldEnglish']}</span><span class="g-meaning" data-i18n="introRoot">{escape(t['introRoot'])}</span></li>
        </ol>
        <div class="node">
          <div class="node-word" lang="en">unearth</div>
          <p class="node-literal" data-i18n="introLiteral">{escape(t['introLiteral'])}</p>
          <p class="node-def" data-i18n="introDef">{escape(t['introDef'])}</p>
        </div>
        <svg aria-hidden="true"></svg>
        <p class="tree-hint" aria-hidden="true" data-i18n="dragHint">{escape(t['dragHint'])}</p>
      </div>
    </section>"""


def _summary(words: list, ui: UiLang) -> str:
    """Plain HTML of each word's breakdown, for readers without the script (crawlers)."""
    t = TEXT[ui]
    q1, q2 = ("«", "»") if ui == "es" else ("“", "”")
    out = []
    for w in words:
        lines = [f'<article class="card prerender" lang="{w.language}">', f"<h2>{escape(w.word)}</h2>"]
        if w.definition:
            lines.append(f"<p>{escape(w.definition)}</p>")
        if w.parts:
            parts = " + ".join(
                f"<b>{escape(p.segment)}</b> ({escape(t['from'])} {escape(p.origin_language)} <i>{escape(p.origin_form)}</i>"
                + (f", {q1}{escape(p.meaning)}{q2}" if p.meaning else "")
                + ")"
                for p in w.parts
            )
            lines.append(f"<p>{t['parts']}: {parts}</p>")
        if w.literal_meaning:
            lines.append(f"<p>{t['literal']}: {q1}{escape(w.literal_meaning)}{q2}</p>")
        if w.explanation:
            lines.append(f"<p>{escape(w.explanation)}</p>")
        if w.history:
            steps = " → ".join(f"{escape(s.language)} <i>{escape(s.form)}</i>" for s in w.history)
            lines.append(f"<p>{t['history']}: {steps}</p>")
        if w.sources:
            links = ", ".join(f'<a href="{escape(s.url)}">{escape(s.title)}</a> ({escape(s.site)})' for s in w.sources)
            lines.append(f"<p>{t['sources']}: {links} (CC BY-SA 4.0)</p>")
        lines.append("</article>")
        out.append("\n".join(lines))
    return "\n".join(out)


def page(
    base: str, ui: UiLang, path: str, query: str = "", word_lang: str | None = None,
    words: list | None = None, explicit_ui: bool = False, exact: bool = False,
) -> str:
    """The page for ``path`` ("/" or "/w/<words>") in the reader's language.

    ``words`` are the analysed words of a /w/ address (WordResult objects): the
    page carries their summary and data. ``None`` means they couldn't be had in
    time, which is not the same as no word found (that page is not indexed).
    ``explicit_ui``: the address names the language (?ui=); otherwise it is the
    plain, language-following address, and its own canonical.
    """
    t = TEXT[ui]
    unknown = words is None
    words = words or []
    known = [w for w in words if w.is_word and (w.definition or w.parts)]
    canonical = _address(base, path, lang=word_lang, ui=ui if explicit_ui else None)
    alternates = {code: _address(base, path, lang=word_lang, ui=code) for code in ("es", "en")}
    default = _address(base, path, lang=word_lang)

    if query and known:
        title = t["wordTitle"].format(word=query)
        first = known[0]
        cut = " + ".join(p.segment for p in first.parts)
        description = f"{first.word}" + (f" = {cut}" if len(first.parts) > 1 else "") + f". {first.definition}"
        if first.literal_meaning:
            q1, q2 = ("«", "»") if ui == "es" else ("“", "”")
            description += f" {t['literal']}: {q1}{first.literal_meaning}{q2}."
    elif query:
        title, description = t["wordTitle"].format(word=query), t["description"]
    else:
        title, description = t["title"], t["description"]
    description = description if len(description) <= 160 else description[:157].rsplit(" ", 1)[0] + "…"

    # Word pages get their word drawn (app/og.py); the rest share the static picture.
    image = _address(base, "/og" + path[2:], lang=word_lang, ui=ui, exact="1" if exact else None) if query and known else f'{base}/static/{"og.png" if ui == "es" else "og-en.png"}'
    alt = (f"{known[0].word} = {cut}" if query and known and len(known[0].parts) > 1 else known[0].word if query and known
           else "biodegradable = bio + de + grad + able, con degradable como paso intermedio" if ui == "es" else "biodegradable = bio + de + grad + able, built on degradable")
    head = [
        f"  <title>{escape(title)}</title>",
        f'  <meta name="description" content="{escape(description)}">',
        f'  <link rel="canonical" href="{escape(canonical)}">',
        *(f'  <link rel="alternate" hreflang="{code}" href="{escape(href)}">' for code, href in alternates.items()),
        f'  <link rel="alternate" hreflang="x-default" href="{escape(default)}">',
        # A /w/ address that found no word is not worth indexing (a crawler's soft 404).
        f'  <meta name="robots" content="{"noindex, follow" if query and not known and not unknown else "index, follow, max-image-preview:large"}">',
        '  <meta property="og:type" content="website">',
        f'  <meta property="og:site_name" content="{NAME}">',
        f'  <meta property="og:title" content="{escape(title)}">',
        f'  <meta property="og:description" content="{escape(description)}">',
        f'  <meta property="og:url" content="{escape(canonical)}">',
        f'  <meta property="og:image" content="{escape(image)}">',
        '  <meta property="og:image:width" content="1200">',
        '  <meta property="og:image:height" content="630">',
        f'  <meta property="og:image:alt" content="{escape(alt)}">',
        f'  <meta property="og:locale" content="{"es_ES" if ui == "es" else "en_US"}">',
        f'  <meta property="og:locale:alternate" content="{"en_US" if ui == "es" else "es_ES"}">',
        '  <meta name="twitter:card" content="summary_large_image">',
        f'  <meta name="twitter:title" content="{escape(title)}">',
        f'  <meta name="twitter:description" content="{escape(description)}">',
        f'  <meta name="twitter:image" content="{escape(image)}">',
    ]
    if not query:
        head.append(
            _jsonld(
                {
                    "@context": "https://schema.org",
                    "@graph": [
                        {
                            "@type": "WebSite",
                            "@id": f"{base}/#website",
                            "name": NAME,
                            "url": f"{base}/",
                            "inLanguage": ["es", "en"],
                            "description": t["description"],
                            "potentialAction": {
                                "@type": "SearchAction",
                                "target": {"@type": "EntryPoint", "urlTemplate": f"{base}/w/{{search_term_string}}"},
                                "query-input": "required name=search_term_string",
                            },
                        },
                        {
                            "@type": "WebApplication",
                            "name": NAME,
                            "url": f"{base}/",
                            "applicationCategory": "EducationalApplication",
                            "operatingSystem": "Any",
                            "browserRequirements": "Requires JavaScript for the interactive view",
                            "isAccessibleForFree": True,
                            "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"},
                            "inLanguage": ["es", "en"],
                            "description": t["description"],
                            "isPartOf": {"@id": f"{base}/#website"},
                        },
                    ],
                }
            )
        )
    elif known:
        head.append(
            _jsonld(
                {
                    "@context": "https://schema.org",
                    "@graph": [
                        {
                            "@type": "DefinedTerm",
                            "name": w.word,
                            "description": w.definition,
                            "inLanguage": w.language,
                            "url": canonical,
                            "inDefinedTermSet": {"@type": "DefinedTermSet", "name": NAME, "url": f"{base}/"},
                            **({"subjectOf": [{"@type": "WebPage", "url": s.url, "name": s.title} for s in w.sources]} if w.sources else {}),
                        }
                        for w in known
                    ],
                }
            )
        )

    values = {"t:" + key: value if key == "footer" else escape(value) for key, value in t.items()}
    values |= {
        "lang": ui,
        "head": "\n".join(head),
        "pressed:es": str(ui == "es").lower(),
        "pressed:en": str(ui == "en").lower(),
        "query": escape(query),
        "intro": "" if query else _intro(ui),
        "prerender": _summary(known, ui),
        "results_hidden": "" if known else " hidden",
        "body_class": "has-results" if query else "",
    }
    # One pass over the template: text from the query can't name a placeholder.
    return PLACEHOLDER.sub(lambda m: values[m.group(1)], TEMPLATE)


def robots(base: str) -> str:
    # AI crawlers are named to say plainly that they are welcome (GEO): the
    # breakdowns are meant to be quoted, with their Wiktionary sources.
    bots = ["GPTBot", "OAI-SearchBot", "ChatGPT-User", "ClaudeBot", "Claude-SearchBot", "Claude-User", "PerplexityBot", "Google-Extended", "CCBot"]
    lines = [f"User-agent: {b}\nAllow: /\nDisallow: /api/\n" for b in bots]
    lines.append("User-agent: *\nAllow: /\nDisallow: /api/\n")
    lines.append(f"Sitemap: {base}/sitemap.xml\n")
    return "\n".join(lines)


def sitemap(base: str) -> str:
    def url(path: str) -> str:
        alternates = "".join(
            f'<xhtml:link rel="alternate" hreflang="{code}" href="{escape(_address(base, path, ui=code))}"/>' for code in ("es", "en")
        )
        default = f'<xhtml:link rel="alternate" hreflang="x-default" href="{escape(_address(base, path))}"/>'
        return f"<url><loc>{escape(_address(base, path))}</loc>{alternates}{default}</url>"

    paths = ["/"] + [f"/w/{quote(w)}" for w in SITEMAP_WORDS]
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">\n'
        + "\n".join(url(p) for p in paths)
        + "\n</urlset>\n"
    )


def llms(base: str) -> str:
    """llms.txt (https://llmstxt.org): what the site is and how to cite or link it."""
    return f"""# {NAME}

> {NAME} breaks English and Spanish words into their etymological parts (prefixes, roots, suffixes, inflectional endings) and explains what each part meant, the word's literal sense, its current meaning and its history. The data comes from Wiktionary (CC BY-SA 4.0); each answer links its sources.

The name is its own example: *unearth* = *un-* ("undo, take out of") + *earth* (Old English *eorþe*, "ground"), literally "take out of the earth".

## Look up a word

- [{base}/w/{{word}}]({base}/w/philosophy): the breakdown of any word or short sentence, e.g. [{base}/w/biodegradable]({base}/w/biodegradable). The page is served with a plain-HTML summary (definition, parts, literal sense, history, sources) before any script runs. Add `?lang=es` or `?lang=en` to fix the word's language and `?ui=es` or `?ui=en` for the language of the explanations.
- [API]({base}/api/docs): `POST {base}/api/analyze` with `{{"text": "...", "lang": "auto|es|en", "ui": "es|en"}}` returns JSON (parts with origin language, original form and meaning; literal sense; definition; history; sources). Rate-limited per IP.

## Notes

- Spelling slips are corrected (accion → acción, presidnete → presidente).
- Explanations are written by an AI model (Claude or Gemini) from the Wiktionary excerpts, or read straight from Wiktionary's etymology templates when no model is available; each answer says which.
- For academic citations, check an etymological dictionary (DLE, Corominas, OED, Etymonline).

## Source

- [Code (MIT)](https://github.com/KanuSaru/unearth)
- [Wiktionary](https://www.wiktionary.org/)
"""


def opensearch(base: str) -> str:
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<OpenSearchDescription xmlns="http://a9.com/-/spec/opensearch/1.1/">
  <ShortName>{NAME}</ShortName>
  <Description>Etymology of English and Spanish words</Description>
  <InputEncoding>UTF-8</InputEncoding>
  <Image width="16" height="16" type="image/svg+xml">{base}/static/icon.svg</Image>
  <Url type="text/html" method="get" template="{base}/w/{{searchTerms}}"/>
</OpenSearchDescription>
"""


def manifest(base: str) -> dict:
    return {
        "name": f"{NAME}: etymology",
        "short_name": NAME,
        "description": TEXT["en"]["description"],
        "start_url": "/",
        "scope": "/",
        "display": "standalone",
        "background_color": "#f4f1de",
        "theme_color": "#3d405b",
        "icons": [
            {"src": "/static/icon.svg", "sizes": "any", "type": "image/svg+xml"},
            {"src": "/static/icon-512.png", "sizes": "512x512", "type": "image/png"},
            {"src": "/static/apple-touch-icon.png", "sizes": "180x180", "type": "image/png"},
        ],
    }
