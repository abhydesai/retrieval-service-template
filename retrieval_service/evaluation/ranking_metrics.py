"""NDCG, precision and the labelled share of one ranking, and their means over queries."""

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

CUT = 10


@dataclass(frozen=True)
class RankingScores:
    """The three metrics of one query's first 10 results."""

    ndcg: float
    precision: float
    labelled_share: float


@dataclass(frozen=True)
class MeanScores:
    """The means over the queries that were scored, and how many were left out."""

    ndcg: float
    precision: float
    labelled_share: float
    queries: int
    left_out: int


def score_ranking(
    result_ids: Sequence[str], grades: Mapping[str, int]
) -> RankingScores | None:
    """The metrics of one ranking, or None for a query with no label above grade 0.

    `grades` holds every label of the query. A result with no label counts as grade 0.
    """
    best_gain = _discounted_gain(sorted(grades.values(), reverse=True)[:CUT])
    if best_gain == 0:
        return None
    first = result_ids[:CUT]
    gain = _discounted_gain([grades.get(result_id, 0) for result_id in first])
    # Divided by the cut, not by the number of results, so a short list scores lower.
    return RankingScores(
        ndcg=gain / best_gain,
        precision=sum(grades.get(result_id, 0) > 0 for result_id in first) / CUT,
        labelled_share=sum(result_id in grades for result_id in first) / CUT,
    )


def mean_scores(scores: Sequence[RankingScores | None]) -> MeanScores:
    """The mean of each metric over the queries that have scores."""
    scored = [score for score in scores if score is not None]
    count = len(scored) or 1
    return MeanScores(
        ndcg=sum(score.ndcg for score in scored) / count,
        precision=sum(score.precision for score in scored) / count,
        labelled_share=sum(score.labelled_share for score in scored) / count,
        queries=len(scored),
        left_out=len(scores) - len(scored),
    )


def _discounted_gain(grades_in_order: Sequence[int]) -> float:
    return sum(
        grade / math.log2(rank + 1) for rank, grade in enumerate(grades_in_order, start=1)
    )
