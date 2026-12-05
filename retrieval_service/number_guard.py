"""Whether a text holds every number of a query."""

from collections.abc import Mapping, Sequence

from retrieval_service.read_numbers import NumberRead, UnitWord, read_numbers


def text_holds_every_number(
    query_numbers: Sequence[NumberRead],
    text: str,
    unit_words: Mapping[str, UnitWord],
    unit_tolerance: float,
) -> bool:
    """True when each number of the query has a match among the numbers of the text."""
    if not query_numbers:
        return True
    text_numbers = read_numbers(text, unit_words)
    return all(
        any(_matches(wanted, found, unit_tolerance) for found in text_numbers)
        for wanted in query_numbers
    )


def _matches(wanted: NumberRead, found: NumberRead, unit_tolerance: float) -> bool:
    if wanted.kind == "code" or found.kind == "code":
        return wanted.kind == found.kind and wanted.value == found.value
    if wanted.kind == "quantity" and found.kind == "quantity":
        return _same_quantity(wanted, found, unit_tolerance)
    # A unit on one side only: the numbers as written must be equal.
    return wanted.value == found.value


def _same_quantity(wanted: NumberRead, found: NumberRead, unit_tolerance: float) -> bool:
    if wanted.unit_kind != found.unit_kind:
        return False
    if wanted.in_base_unit is None or found.in_base_unit is None:
        return False
    larger = max(wanted.in_base_unit, found.in_base_unit)
    return abs(wanted.in_base_unit - found.in_base_unit) <= unit_tolerance * larger
