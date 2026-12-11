"""Small wikitext pages shaped like the real ones (written for the tests)."""

PRESIDENT = """{{also|President}}
==English==
{{wp}}

===Pronunciation===
* {{IPA|en|/ˈpɹɛzɪdənt/}}

===Etymology===
From {{der|en|fro|president}}, from {{der|en|la|praesidēns||presiding over}}.<ref>{{R:OED}}</ref>
The verb is composed from {{m|la|prae||before}} and {{m|la|sedeō||sit}}.

===Noun===
{{en-noun}}

# The [[head of state]] of a [[republic]].
#: {{ux|en|The president spoke.}}
#* {{quote-book|en|year=1900|passage=A quotation.}}
# A person [[presiding]] over a [[meeting]].

====Translations====
{{trans-top|head of state}}
* Spanish: {{t+|es|presidente}}
{{trans-bottom}}

==French==
===Etymology===
From Latin.

[[Category:en:People]]
"""

CORRIENDO = """==Spanish==

===Verb===
{{head|es|gerund}}

# {{es-verb form of|correr}}
"""

CORRER_EN = """==Spanish==

===Etymology===
{{inh+|es|osp|correr}}, from {{inh|es|la|currere}}.

===Verb===
{{es-verb}}

# to [[run]], to [[jog]]
"""

CORRER_ES = """== {{lengua|es}} ==
{{pron-graf}}

=== Etimología ===
{{etimología|la|currere}}.

==== {{verbo intransitivo|es}} ====
;1: Desplazarse [[rápido|rápidamente]].
{{ejemplo|Corría por el parque.}}
"""

ANIMAL = """==English==
===Etymology===
From {{der|en|la|animal}}.
===Noun===
# A living creature.

==Spanish==
===Etymology===
{{inh|es|la|animal}}.
===Noun===
# [[animal]]
"""


def query_response(pages: dict[str, str | None], normalized=None, redirects=None) -> dict:
    """An action=query answer (formatversion=2) for the given title -> wikitext pairs."""
    out = []
    for title, text in pages.items():
        if text is None:
            out.append({"title": title, "missing": True})
        else:
            out.append({"title": title, "revisions": [{"slots": {"main": {"content": text}}}]})
    query: dict = {"pages": out}
    if normalized:
        query["normalized"] = normalized
    if redirects:
        query["redirects"] = redirects
    return {"batchcomplete": True, "query": query}
