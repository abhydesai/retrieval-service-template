"""The numbers in a text, each as a bare number, a quantity or a code number."""

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Literal

import pint

# A comma between digits that is followed by exactly three digits, as in "1,299".
THOUSANDS_COMMA = re.compile(r"(?<=\d),(?=\d{3}(?!\d))")
# The x of a size such as "18x18".
X_BETWEEN_NUMBERS = re.compile(r"(?<=\d)x(?=\d)")
# A fraction, with a whole number before it or not, or a whole or decimal number. The
# lookbehinds keep a match from starting inside a number. A decimal may start with its
# point, as in ".5", but not after a letter or digit, as in "no.5".
NUMBER = re.compile(
    r"(?<!\d)(?<!\d\.)(?:(?:(?P<whole>\d+)[ -])?(?P<over>\d+)/(?P<under>[1-9]\d*)"
    r"|(?P<plain>\d+(?:\.\d+)?|(?<![^\W_])\.\d+))"
)
# What may follow a number as its unit: a word after an optional space or hyphen, or a
# mark directly after it. A mark before a letter is an apostrophe, as in "the 90's".
UNIT_AFTER_NUMBER = re.compile(r"[ -]?([^\W\d_]+)(?![^\W_])|([\"'%])(?![^\W\d_])")


@dataclass(frozen=True)
class UnitWord:
    """A unit word's kind of quantity, and one of it in the base unit of that kind."""

    kind: str
    in_base_unit: float


@dataclass(frozen=True)
class NumberRead:
    """One number of a text. A quantity also has its kind and its size in base units."""

    kind: Literal["bare", "quantity", "code"]
    value: float
    unit_kind: str | None = None
    in_base_unit: float | None = None


def prepare_unit_words(
    words: Iterable[str], aliases: Mapping[str, str]
) -> dict[str, UnitWord]:
    """Each unit word of the settings with its kind and size, as the units library gives.

    A word the library cannot read raises the library's error, which names the word. Only
    units that convert by a factor are held, so a temperature is out of scope.
    """
    registry = pint.UnitRegistry()
    unit_words = {}
    for word in words:
        one = registry.Quantity(1, aliases.get(word, word)).to_base_units()
        unit_words[word.lower()] = UnitWord(str(one.units), float(one.magnitude))
    return unit_words


def read_numbers(text: str, unit_words: Mapping[str, UnitWord]) -> list[NumberRead]:
    """The numbers of a text in order, read the same way for a query and a document."""
    text = THOUSANDS_COMMA.sub("", text.lower())
    text = X_BETWEEN_NUMBERS.sub(" ", text)
    return [_read_number(text, match, unit_words) for match in NUMBER.finditer(text)]


def _read_number(
    text: str, match: re.Match[str], unit_words: Mapping[str, UnitWord]
) -> NumberRead:
    value = _value(match)
    letter_before = match.start() > 0 and text[match.start() - 1].isalpha()
    if not letter_before:
        unit = _unit_after(text, match.end(), unit_words)
        if unit:
            return NumberRead("quantity", value, unit.kind, value * unit.in_base_unit)
    if letter_before or text[match.end() : match.end() + 1].isalpha():
        return NumberRead("code", value)
    return NumberRead("bare", value)


def _value(match: re.Match[str]) -> float:
    if match["plain"]:
        return float(match["plain"])
    return int(match["whole"] or 0) + int(match["over"]) / int(match["under"])


def _unit_after(
    text: str, position: int, unit_words: Mapping[str, UnitWord]
) -> UnitWord | None:
    following = UNIT_AFTER_NUMBER.match(text, position)
    if not following:
        return None
    return unit_words.get(following[1] or following[2])
