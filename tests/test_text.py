from app.text import detect_language, tokenize


def test_tokenize_marks_stopwords_of_the_language():
    tokens = tokenize("El presidente habló con la prensa.", "es")
    assert [t.text for t in tokens] == ["El", "presidente", "habló", "con", "la", "prensa"]
    assert [t.analyzed for t in tokens] == [False, True, True, False, False, True]
    assert tokens[1].key == "presidente"


def test_tokenize_keeps_hyphenated_words_and_lowercases_keys():
    tokens = tokenize("Well-being matters", "en")
    assert tokens[0].text == "Well-being" and tokens[0].key == "well-being"


def test_a_lone_stopword_is_still_analysed():
    assert tokenize("para", "es")[0].analyzed is True


def test_detect_language():
    assert detect_language("inmortalidad") is None
    assert detect_language("acción") == "es"
    assert detect_language("the people of the city") == "en"
    assert detect_language("la gente de la ciudad") == "es"


def test_decomposed_accents_stay_in_one_word():
    tokens = tokenize("acci\u006f\u0301n", "es")  # "acción" with a combining acute accent
    assert [t.key for t in tokens] == ["acción"]
