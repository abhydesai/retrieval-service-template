"""The range on a difference of two means, from resampling the queries."""

import random
from collections.abc import Sequence
from dataclasses import dataclass

RESAMPLES = 1000
SEED = 0
# The share of the resampled differences left outside the range at each end, for 95%.
OUTSIDE_EACH_END = 0.025


@dataclass(frozen=True)
class DifferenceWithRange:
    """The first mean minus the second, and the range that holds 95% of the resamples."""

    difference: float
    low: float
    high: float

    def holds_zero(self) -> bool:
        """True when the data does not separate the two."""
        return self.low <= 0 <= self.high


def range_on_difference(
    first: Sequence[float], second: Sequence[float]
) -> DifferenceWithRange:
    """The difference of the means of two ways' scores for the same queries, in order.

    Each resample draws queries with replacement and takes both scores of each drawn
    query, so a query that is hard for both ways does not widen the range.
    """
    if not first or len(first) != len(second):
        raise ValueError("the two ways need a score for each of the same queries")
    differences = [a - b for a, b in zip(first, second, strict=True)]
    count = len(differences)
    # A generator of its own with a fixed seed: the range is the same on every run.
    generator = random.Random(SEED)
    resampled = sorted(
        sum(generator.choices(differences, k=count)) / count for _ in range(RESAMPLES)
    )
    outside = int(RESAMPLES * OUTSIDE_EACH_END)
    return DifferenceWithRange(
        difference=sum(differences) / count,
        low=resampled[outside],
        high=resampled[RESAMPLES - 1 - outside],
    )
