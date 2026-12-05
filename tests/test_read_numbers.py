"""Rules 8 and 9: the numbers read from a text, with the units of the example settings."""

import tomllib
from pathlib import Path

import pint
import pytest

from retrieval_service.read_numbers import (
    NumberRead,
    UnitWord,
    prepare_unit_words,
    read_numbers,
)

EXAMPLE_SETTINGS = Path(__file__).parent.parent / "retrieval.example.toml"


@pytest.fixture(scope="module")
def unit_words() -> dict[str, UnitWord]:
    units = tomllib.loads(EXAMPLE_SETTINGS.read_text())["units"]
    return prepare_unit_words(units["words"], units["aliases"])


def kinds_and_values(numbers: list[NumberRead]) -> list[tuple[str, float]]:
    return [(number.kind, number.value) for number in numbers]


def test_every_unit_word_of_the_example_settings_is_read_as_the_kind_it_is_listed_under(
    unit_words: dict[str, UnitWord],
) -> None:
    units = tomllib.loads(EXAMPLE_SETTINGS.read_text())["units"]
    one_word_of_each_kind = [
        "in",
        "lb",
        "qt",
        "hr",
        "w",
        "v",
        "mah",
        "wh",
        "gb",
        "hz",
        "%",
    ]

    assert set(unit_words) == set(units["words"])
    assert len({unit_words[word].kind for word in one_word_of_each_kind}) == 11
    assert unit_words["gb"].kind == unit_words["mb"].kind == "bit"
    assert unit_words["ah"].kind == unit_words["mah"].kind
    assert unit_words["'"] == unit_words["foot"]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("15 inch monitor", [("quantity", 15)]),
        ('15" monitor', [("quantity", 15)]),
        ("200g jar", [("quantity", 200)]),
        ("90-day warranty", [("quantity", 90)]),
        ("6' rug", [("quantity", 6)]),
        ("1080p screen", [("code", 1080)]),
        ("part w003096809", [("code", 3096809)]),
        ("5 drawer chest", [("bare", 5)]),
        ("kpf 2820", [("bare", 2820)]),
        ("kpf-2820", [("bare", 2820)]),
        ("800 lumens", [("bare", 800)]),
        ("1,299 dollars", [("bare", 1299)]),
        ("18x18 pillow", [("bare", 18), ("bare", 18)]),
        ("a desk from the 90's", [("bare", 90)]),
        (".5 inch pipe", [("quantity", 0.5)]),
        ("perfume no.5", [("bare", 5)]),
        ("no number here", []),
    ],
)
def test_a_number_is_read_as_a_quantity_a_code_number_or_a_bare_number(
    text: str, expected: list[tuple[str, float]], unit_words: dict[str, UnitWord]
) -> None:
    assert kinds_and_values(read_numbers(text, unit_words)) == expected


def test_a_quantity_is_converted_to_the_base_unit_of_its_kind(
    unit_words: dict[str, UnitWord],
) -> None:
    (inches,) = read_numbers("15 Inch", unit_words)
    (centimetres,) = read_numbers("38.1cm", unit_words)

    assert inches.unit_kind == centimetres.unit_kind
    assert inches.in_base_unit == pytest.approx(0.381)
    assert centimetres.in_base_unit == pytest.approx(0.381)


@pytest.mark.parametrize(
    ("text", "value"),
    [("3 1/2 inch", 3.5), ("3-1/2 inch", 3.5), ("1/2 inch", 0.5), ("3.5 inch", 3.5)],
)
def test_a_fraction_and_a_whole_number_with_a_fraction_are_read_as_one_value(
    text: str, value: float, unit_words: dict[str, UnitWord]
) -> None:
    assert kinds_and_values(read_numbers(text, unit_words)) == [("quantity", value)]


def test_a_unit_word_the_units_library_cannot_read_is_an_error() -> None:
    with pytest.raises(pint.UndefinedUnitError, match="sofas"):
        prepare_unit_words(["sofas"], {})
