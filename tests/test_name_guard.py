"""Rules 13 and 14: which texts hold the names of a query."""

from retrieval_service.name_guard import text_holds_every_name


def test_a_text_holds_a_name_whatever_the_case_and_punctuation() -> None:
    assert text_holds_every_name(["gracie oaks"], "Sofa by Gracie-Oaks, in blue")
    assert text_holds_every_name(["Gracie Oaks!"], "gracie oaks sofa")


def test_a_text_does_not_hold_a_name_whose_words_are_apart_or_out_of_order() -> None:
    assert not text_holds_every_name(["gracie oaks"], "oaks by gracie")
    assert not text_holds_every_name(["gracie oaks"], "gracie and the oaks")
    assert not text_holds_every_name(["gracie oaks"], "gracie")
    assert not text_holds_every_name(["oak"], "gracie oaks")


def test_a_text_must_hold_every_name() -> None:
    assert text_holds_every_name(["gracie oaks", "acme"], "acme table for gracie oaks")
    assert not text_holds_every_name(["gracie oaks", "acme"], "gracie oaks table")


def test_every_text_passes_when_the_query_has_no_tagged_name() -> None:
    assert text_holds_every_name([], "any text")
    assert text_holds_every_name([], "")
