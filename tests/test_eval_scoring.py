"""The eval's scoring (evals/run.py) and its word list."""

import json
from pathlib import Path

from evals.run import boundary_f1, cuts, score, summary

WORDS = json.loads((Path(__file__).parent.parent / "evals" / "words.json").read_text(encoding="utf-8"))["words"]


def test_cuts_are_the_positions_between_segments():
    assert cuts(["bio", "degrad", "able"]) == {3, 9}
    assert cuts(["mesa"]) == set()


def test_boundary_f1_takes_the_closest_accepted_breakdown():
    accepted = [["bio", "degrad", "able"], ["bio", "de", "grad", "able"]]
    assert boundary_f1(["bio", "de", "grad", "able"], accepted) == 1.0
    assert boundary_f1(["bio", "degradable"], accepted) == 2 * 1 * 0.5 / 1.5  # one of two cuts
    assert boundary_f1(["mesa"], [["mesa"]]) == 1.0
    assert boundary_f1(["mesa"], [["mes", "a"]]) == 0.0


def test_score_separates_wrong_misspelt_and_failed():
    accepted = [["telé", "fono"]]
    assert score("teléfono", accepted, ["Telé", "fono"])["right"]
    assert score("teléfono", accepted, ["tele", "fono"])["misspelt"]  # the accent was lost
    assert score("teléfono", accepted, None)["failed"]
    wrong = score("teléfono", accepted, ["teléfono"])
    assert not wrong["right"] and not wrong["misspelt"] and wrong["f1"] == 0.0


def test_every_accepted_breakdown_spells_its_word():
    assert len(WORDS) >= 50
    for w in WORDS:
        assert w["lang"] in ("es", "en")
        for accepted in w["accept"]:
            assert "".join(accepted).lower() == w["word"].lower(), (w["word"], accepted)


def test_summary_counts_failed_words_against_the_total():
    records = [
        {"right": True, "f1": 1.0, "misspelt": False, "failed": False, "seconds": 1.0},
        {"right": False, "f1": 0.5, "misspelt": False, "failed": False, "seconds": 3.0},
        {"right": False, "f1": 0.0, "misspelt": False, "failed": True, "seconds": 0.0},
    ]
    totals = summary(records)
    assert totals["words"] == 3
    assert totals["right"] == 1 / 3
    assert totals["boundary_f1"] == 0.5
    assert totals["failed"] == 1
    assert totals["median_seconds"] == 1.0


def test_summary_of_no_words():
    assert summary([])["right"] == 0.0
