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


# Pages in the compact {{ety}} syntax that English Wiktionary now uses, shaped
# like the real ones for presidente and its parts.
PRESIDENTE_EN = """==Spanish==
===Etymology===
{{ety|es|:lbor|la:praesidēns<alt:praesidentem><t:presiding over>|:af<surf>|presidir|-ente|text=+|tree=1}}

===Noun===
{{es-noun|m}}

# [[president]], [[head]] {{gl|leader}}
"""

PRESIDENTE_ES = """== {{lengua|es}} ==
=== Etimología ===
{{etimología|la|praesidens}}, participio {{etim|la|praesidere}}, y este {{etim|la|sedere}}, {{etim|ine-pro|*sed-}}.

=== {{sustantivo femenino y masculino|es}} ===
;1 {{csem|política}}: Jefe de estado en algunos sistemas republicanos de gobierno.
"""

PRESIDIR_EN = """==Spanish==
===Etymology===
{{ety|es|:der|la:praesideō<alt:praesidēre>|text=+|tree=1}}

===Verb===
# to [[preside]]
"""

ENTE_EN = """==Spanish==
===Etymology===
{{ety|es|:lbor|la:-ēns<alt:-entem>|text=+|tree=1}}

===Suffix===
# {{non-gloss|Forms adjectives and nouns of agent from verbs.}}
"""

NINO_EN = """==Spanish==
===Etymology===
{{ety|es|:inh|osp:ninno<ety:inh<la-vul:*ninnus>>|text=++|tree=1}}, probably imitative of infantile language; also could have originated from {{der|es|la|minimus}}.

===Noun===
# [[child]], [[boy]]
"""

PUEDO = """==Spanish==
===Verb===
# {{es-verb form of|poder}}
"""

PODER_EN = """==Spanish==
===Etymology===
{{ety|es|:inh|osp:poder<ety:inh<la-vul:*potēre>>|text=++|tree=1}}

===Verb===
# to [[be able]], [[can]]
"""

IMMORTAL = """==English==
===Etymology===
From {{af|en|in-|mortal}}.

===Adjective===
# Not susceptible to death.
"""
