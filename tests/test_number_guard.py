"""Rules 10 to 12: which texts hold the numbers of a query."""

import pytest

from retrieval_service.number_guard import text_holds_every_number
from retrieval_service.read_numbers import prepare_unit_words, read_numbers

UNIT_WORDS = prepare_unit_words(["inch", "in", '"', "cm", "watt"], aliases={'"': "inch"})


def holds(query: str, text: str) -> bool:
    query_numbers = read_numbers(query, UNIT_WORDS)
    return text_holds_every_number(query_numbers, text, UNIT_WORDS, unit_tolerance=0.01)


@pytest.mark.parametrize(
    ("text", "passes"),
    [
        ("15 inch monitor", True),
        ("15 in monitor", True),
        ('15" monitor', True),
        ("38.1 cm monitor", True),
        ("screen size : 15", True),
        ("16 inch monitor", False),
        ("15.6 inch monitor", False),
        ("15 cm monitor", False),
        ("15 watt monitor", False),
    ],
)
def test_each_row_of_the_15_inch_monitor_table_passes_or_fails_as_the_spec_says(
    text: str, passes: bool
) -> None:
    assert holds("15 inch monitor", text) is passes


def test_a_quantity_exactly_at_the_tolerance_matches_and_one_just_outside_does_not() -> (
    None
):
    assert holds("100 cm shelf", "99 cm shelf")
    assert holds("99 cm shelf", "100 cm shelf")
    assert not holds("100 cm shelf", "98.9 cm shelf")


def test_a_bare_number_of_the_query_matches_a_bare_number_or_a_quantity_as_written() -> (
    None
):
    assert holds("5 drawer chest", "chest with 5 drawers")
    assert holds("monitor 15", "15 inch monitor")
    assert not holds("5 drawer chest", "chest with 6 drawers")


def test_a_code_number_of_the_query_matches_only_a_number_inside_a_code() -> None:
    assert holds("1080p tv", "a 1080p television")
    assert holds("1080p tv", "model hd1080")
    assert not holds("1080p tv", "1080 pieces")
    assert not holds("1080p tv", "1080 inch screen")
    assert not holds("1080 tv", "a 1080p television")


def test_every_number_of_the_query_needs_a_match_and_one_number_can_match_twice() -> None:
    assert holds("18x18 pillow", "18 inch square pillow")
    assert holds("18x20 pillow", "pillow 20 by 18")
    assert not holds("18x20 pillow", "18 inch square pillow")


def test_every_text_passes_when_the_query_has_no_number() -> None:
    assert holds("blue velvet sofa", "a sofa")
    assert holds("blue velvet sofa", "sofa with 3 seats")
