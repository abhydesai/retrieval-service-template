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


# The unit words of the example settings, by the kind of quantity each must be read as.
WORDS_OF_EACH_KIND = [
    "inch inches in \" foot feet ft ' yard yards yd mm cm meter meters",
    "ounce ounces oz pound pounds lb lbs g gram grams kg",
    "quart quarts qt gallon gallons gal ml liter liters",
    "second seconds sec minute minutes min hour hours hr day days week weeks",
    "month months year years",
    "watt watts w kw",
    "volt volts v",
    "mah ah",
    "wh",
    "mb gb tb",
    "hz khz mhz ghz",
    "percent %",
]


def test_every_unit_word_of_the_example_settings_is_read_as_the_kind_it_is_listed_under(
    unit_words: dict[str, UnitWord],
) -> None:
    groups = [group.split() for group in WORDS_OF_EACH_KIND]
    kinds = [{unit_words[word].kind for word in group} for group in groups]

    assert {word for group in groups for word in group} == set(unit_words)
    assert all(len(kinds_of_group) == 1 for kinds_of_group in kinds)
    # Two of the groups are times, written as two lines to keep the lines short.
    assert len(set.union(*kinds)) == len(groups) - 1
    assert unit_words["gb"].kind == "bit"
    assert unit_words["'"] == unit_words["foot"]
    assert unit_words["ml"].in_base_unit * 1000 == pytest.approx(
        unit_words["liter"].in_base_unit
    )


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
        ("18x 20 pillow", [("bare", 18), ("bare", 20)]),
        ("18x1/2 inch strip", [("bare", 18), ("quantity", 0.5)]),
        ("18x.5 inch strip", [("bare", 18), ("quantity", 0.5)]),
        ("perfume no.5", [("bare", 5)]),
        ("no number here", []),
    ],
)
def test_a_number_is_read_as_a_quantity_a_code_number_or_a_bare_number(
    text: str, expected: list[tuple[str, float]], unit_words: dict[str, UnitWord]
) -> None:
    assert kinds_and_values(read_numbers(text, unit_words)) == expected


def test_the_x_of_a_size_is_not_read_as_a_unit_when_x_is_a_unit_word() -> None:
    with_x = prepare_unit_words(["x"], {"x": "dimensionless"})

    assert kinds_and_values(read_numbers("18x18", with_x)) == [("bare", 18), ("bare", 18)]
    assert kinds_and_values(read_numbers("10x zoom", with_x)) == [("quantity", 10)]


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
    [
        ("3 1/2 inch", 3.5),
        ("3-1/2 inch", 3.5),
        ("1/2 inch", 0.5),
        ("3.5 inch", 3.5),
        ("3½ inch", 3.5),
        ("3 ½ inch", 3.5),
        ("3-½ inch", 3.5),
        ("¾ inch", 0.75),
    ],
)
def test_a_fraction_and_a_whole_number_with_a_fraction_are_read_as_one_value(
    text: str, value: float, unit_words: dict[str, UnitWord]
) -> None:
    assert kinds_and_values(read_numbers(text, unit_words)) == [("quantity", value)]


def test_a_unit_word_the_units_library_cannot_read_is_an_error() -> None:
    with pytest.raises(pint.UndefinedUnitError, match="sofas"):
        prepare_unit_words(["sofas"], {})


def test_a_unit_word_that_does_not_convert_by_a_factor_is_refused() -> None:
    with pytest.raises(ValueError, match="degrees"):
        prepare_unit_words(["degrees"], {"degrees": "degC"})
