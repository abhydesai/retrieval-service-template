"""Rule 15: a filter as the conditions of a query."""

from retrieval_service.filter_conditions import filter_conditions


def test_a_filter_becomes_one_condition_per_key() -> None:
    conditions, parameters = filter_conditions({"colour": "red", "drawers": 5})

    assert len(conditions) == 2
    assert parameters == ["colour", '"red"', "drawers", "5"]


def test_a_condition_keeps_the_kind_of_its_value() -> None:
    _, parameters = filter_conditions({"a": 5, "b": "5", "c": True, "d": 1})

    assert parameters[1::2] == ["5", '"5"', "true", "1"]


def test_an_empty_filter_gives_no_condition() -> None:
    assert filter_conditions({}) == ([], [])
