"""Rule 35: the range on a difference of two means."""

import pytest

from retrieval_service.evaluation.resample_queries import range_on_difference

HYBRID = [0.9, 0.4, 0.7, 0.2, 0.8, 0.6, 0.5, 0.3]
VECTOR = [0.7, 0.5, 0.6, 0.2, 0.5, 0.6, 0.1, 0.4]


def test_the_range_is_the_same_on_every_run_and_lies_around_the_difference() -> None:
    first_run = range_on_difference(HYBRID, VECTOR)

    assert range_on_difference(HYBRID, VECTOR) == first_run
    assert first_run.difference == pytest.approx(0.1)
    assert first_run.low < first_run.difference < first_run.high


def test_the_range_holds_0_when_the_two_ways_have_the_same_scores() -> None:
    same = range_on_difference(HYBRID, HYBRID)

    assert (same.difference, same.low, same.high) == (0, 0, 0)
    assert same.holds_zero()


def test_the_range_does_not_hold_0_when_one_way_is_better_on_every_query() -> None:
    better = [score + 0.1 for score in VECTOR]

    assert not range_on_difference(better, VECTOR).holds_zero()


def test_the_range_swaps_its_ends_and_signs_when_the_two_ways_are_swapped() -> None:
    forward = range_on_difference(HYBRID, VECTOR)
    backward = range_on_difference(VECTOR, HYBRID)

    assert backward.difference == pytest.approx(-forward.difference)
    assert (backward.low, backward.high) == pytest.approx((-forward.high, -forward.low))


@pytest.mark.parametrize(("first", "second"), [([], []), ([0.5, 0.6], [0.5])])
def test_scores_that_are_empty_or_of_different_lengths_are_refused(
    first: list[float], second: list[float]
) -> None:
    with pytest.raises(ValueError, match="same queries"):
        range_on_difference(first, second)
