from app.wikitemplates import (
    RawPart,
    Step,
    find_templates,
    language_name,
    origin_step,
    parse_term,
    render,
    steps_and_parts,
)

EN = "en.wiktionary.org"
ES = "es.wiktionary.org"


def test_templates_nest_and_split_named_arguments():
    [t] = find_templates("x {{m|la|{{q|a|b}}||gloss|t=sit}} y")
    assert t.name == "m" and t.args == ["la", "{{q|a|b}}", "", "gloss"] and t.named == {"t": "sit"}


def test_an_unclosed_template_ends_the_search():
    assert [t.name for t in find_templates("{{a}} {{b|{{c}}")] == ["a"]


def test_terms_carry_language_form_and_nested_modifiers():
    term = parse_term("osp:correr<ety:inh<la:currō<alt:currere>>><t:to run>")
    assert (term.lang, term.form, term.mods["t"]) == ("osp", "correr", "to run")
    assert term.mods["ety"] == "inh<la:currō<alt:currere>>"
    assert parse_term("-ente") == parse_term("-ente") and parse_term("-ente").lang is None


def test_prose_chain_gives_the_history_newest_first():
    text = "From {{der|en|fro|president}}, from {{der|en|la|praesidēns||presiding over}}. From {{m|la|prae||before}}."
    steps, parts = steps_and_parts(text, "en", EN)
    assert steps == [Step("fro", "president"), Step("la", "praesidēns", "presiding over")]
    assert parts == []


def test_compact_ety_gives_steps_nested_chains_and_parts():
    text = "{{ety|es|:inh|osp:correr<ety:inh<la:currō<alt:currere>>>|text=2}}"
    steps, _ = steps_and_parts(text, "es", EN)
    assert steps == [Step("osp", "correr"), Step("la", "currō")]

    text = "{{ety|es|:lbor|la:praesidēns<t:presiding over>|:af<surf>|presidir|-ente|text=+}}"
    steps, parts = steps_and_parts(text, "es", EN)
    assert steps == [Step("la", "praesidēns", "presiding over")]
    assert [(p.form, p.kind) for p in parts] == [("presidir", "root"), ("-ente", "suffix")]


def test_affix_templates_add_their_implicit_hyphens():
    assert [p.form for p in steps_and_parts("{{suffix|en|immortal|ity}}", "en", EN)[1]] == ["immortal", "-ity"]
    assert [p.form for p in steps_and_parts("{{pre|en|un|believable}}", "en", EN)[1]] == ["un-", "believable"]
    assert [p.form for p in steps_and_parts("{{confix|es|bio|logía}}", "es", EN)[1]] == ["bio-", "-logía"]
    assert [p.form for p in steps_and_parts("{{surf|+af|en|bio-|-logy}}", "en", EN)[1]] == ["bio-", "-logy"]


def test_templates_about_another_language_are_ignored():
    text = "{{der|en|grc|-}} {{suffix|grc|βίος|λογία}}. {{surf|en|bio-|-logy}}"
    steps, parts = steps_and_parts(text, "en", EN)
    assert steps == [] and [p.form for p in parts] == ["bio-", "-logy"]


def test_glosses_come_from_inline_modifiers_and_numbered_arguments():
    _, parts = steps_and_parts("{{af|en|un-<t:not>|believable|t2=able to be believed}}", "en", EN)
    assert [p.gloss for p in parts] == ["not", "able to be believed"]


def test_hedged_alternatives_do_not_join_the_history():
    text = "{{ety|es|:inh|osp:ninno<ety:inh<la-vul:*ninnus>>}}, probably imitative; also could have originated from {{der|es|la|minimus}}."
    steps, _ = steps_and_parts(text, "es", EN)
    assert [s.form for s in steps] == ["ninno", "*ninnus"]


def test_spanish_wiktionary_templates():
    text = "{{etimología|la|immortalitas|diacrítico=immortalĭtas}}, y este {{etim|la|mors|muerte}}."
    steps, _ = steps_and_parts(text, "es", ES)
    assert steps == [Step("la", "immortalĭtas"), Step("la", "mors", "muerte")]
    _, parts = steps_and_parts("{{etimología|prefijo|anti|constitucional}}.", "es", ES)
    assert [(p.form, p.kind) for p in parts] == [("anti-", "prefix"), ("constitucional", "root")]
    _, parts = steps_and_parts("{{etimología|sufijo|constitución|al}}.", "es", ES)
    assert [p.form for p in parts] == ["constitución", "-al"]


def test_duplicate_steps_are_dropped_ignoring_diacritics():
    text = "{{ety|es|:lbor|la:praesidēns}} {{etimología|la|praesidens}}"
    assert len(steps_and_parts(text, "es", ES)[0]) == 1


def test_origin_prefers_the_first_attested_classical_form():
    steps = [Step("enm", "-ite"), Step("fro", "-ite"), Step("la", "-itātem"), Step("ine-pro", "*-teh₂ts")]
    assert origin_step(steps).form == "-itātem"
    assert origin_step([Step("osp", "ninno"), Step("la-vul", "*ninnus")]).form == "*ninnus"
    assert origin_step([Step("enm", "techere")]).form == "techere"
    assert origin_step([]) is None


def test_part_kinds_follow_the_hyphens():
    assert [RawPart(f).kind for f in ("bio-", "-ente", "-o-", "presidir")] == ["prefix", "suffix", "interfix", "root"]


def test_rendering_an_english_section():
    text = "{{bor+|en|la|praesidēns||presiding over}}, equivalent to {{af|en|prae-|sedeō}}. {{root|en|ine-pro|*sed-}}"
    assert render(text, "en") == "Borrowed from Latin praesidēns (“presiding over”), equivalent to prae- + sedeō."
    ety = "{{ety|es|:lbor|la:praesidēns<t:presiding over>|:af<surf>|presidir|-ente|text=+}}"
    assert render(ety, "en") == "Learned borrowing from Latin praesidēns (“presiding over”), by surface analysis, presidir + -ente"
    assert render("{{etymon|en|:inh|enm:techere}}", "en") == ""  # no text= : a tree, not prose


def test_rendering_a_spanish_section():
    text = "{{año de documentación|1350}}. {{etimología|la|praesidens}}, participio {{etim|la|praesidere}}, de {{l+|grc|δῆμος|tr=demos|pueblo}} y {{l+|la|-ire|-īre}}."
    assert render(text, "es") == (
        "Documentado desde 1350. Del latín praesidens, participio del latín praesidere, de δῆμος (demos, «pueblo») y -īre."
    )
    assert render("{{etimología|prefijo|anti|constitucional}}.", "es") == "Del prefijo anti- y constitucional."
    assert render("{{plm|ciencia}} que estudia", "es") == "Ciencia que estudia"


def test_language_names():
    assert language_name("grc", "es") == "griego antiguo" and language_name("grc", "en") == "Ancient Greek"
    assert language_name("xyz-pro", "es") == "xyz-pro"


def test_an_aside_in_parentheses_is_not_a_hedge():
    text = "From {{bor|en|fr|x}}, from {{der|en|la|y}} (compare {{cog|it|z}}), from {{der|en|grc|w}}."
    assert [s.form for s in steps_and_parts(text, "en", EN)[0]] == ["x", "y", "w"]
    text = "From {{der|en|la|y}} (possibly from {{der|en|grc|w}})."
    assert [s.form for s in steps_and_parts(text, "en", EN)[0]] == ["y"]


def test_a_template_cut_off_by_the_excerpt_limit_is_dropped():
    assert render("From {{der|en|la|y}}, from {{der|en|grc|w […]", "en") == "From Latin y, from"
