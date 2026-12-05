"""Rules 31 to 34: NDCG, precision and the labelled share, and the queries left out."""

import math

import pytest

from retrieval_service.evaluation.ranking_metrics import (
    MeanScores,
    RankingScores,
    mean_scores,
    score_ranking,
)


def test_ndcg_equals_a_value_worked_by_hand_with_an_unlabelled_result_counted_as_0() -> (
    None
):
    grades = {"exact": 2, "partial": 1, "exact-not-found": 2, "irrelevant": 0}

    scores = score_ranking(["exact", "no-label", "partial"], grades)

    # Found: 2 at rank 1, 0 at rank 2, 1 at rank 3. Best possible: 2, 2, 1, 0.
    found = 2 / math.log2(2) + 0 + 1 / math.log2(4)
    best = 2 / math.log2(2) + 2 / math.log2(3) + 1 / math.log2(4)
    assert scores is not None
    assert scores.ndcg == pytest.approx(found / best)


def test_ndcg_is_1_for_the_best_order_and_0_when_no_result_has_a_grade_above_0() -> None:
    grades = {"exact": 2, "partial": 1, "irrelevant": 0}

    best = score_ranking(["exact", "partial", "irrelevant"], grades)
    worst = score_ranking(["irrelevant", "no-label"], grades)

    assert best is not None and best.ndcg == pytest.approx(1)
    assert worst is not None and worst.ndcg == 0


def test_only_the_first_10_results_are_scored_against_the_best_possible_10() -> None:
    grades = {f"exact-{number}": 2 for number in range(12)}
    ten_unlabelled = [f"no-label-{number}" for number in range(10)]

    eleventh_is_exact = score_ranking([*ten_unlabelled, "exact-0"], grades)
    ten_of_twelve = score_ranking([f"exact-{number}" for number in range(10)], grades)

    assert eleventh_is_exact == RankingScores(ndcg=0, precision=0, labelled_share=0)
    assert ten_of_twelve is not None and ten_of_twelve.ndcg == pytest.approx(1)
    assert (ten_of_twelve.precision, ten_of_twelve.labelled_share) == (1, 1)


def test_precision_and_the_labelled_share_are_divided_by_10_for_fewer_results() -> None:
    grades = {"exact": 2, "partial": 1, "irrelevant": 0}

    scores = score_ranking(["exact", "partial", "irrelevant", "no-label"], grades)

    assert scores is not None
    assert scores.precision == pytest.approx(0.2)
    assert scores.labelled_share == pytest.approx(0.3)


def test_a_query_with_no_label_of_grade_2_or_1_is_left_out_of_the_means_and_counted() -> (
    None
):
    no_fitting_label = score_ranking(["irrelevant"], {"irrelevant": 0})
    no_label = score_ranking(["anything"], {})
    scored = [RankingScores(1.0, 0.4, 0.6), RankingScores(0.5, 0.2, 0.2)]

    means = mean_scores([scored[0], no_fitting_label, scored[1], no_label])

    assert no_fitting_label is None and no_label is None
    assert (means.ndcg, means.precision, means.labelled_share) == pytest.approx(
        (0.75, 0.3, 0.4)
    )
    assert (means.queries, means.left_out) == (2, 2)


def test_the_means_are_0_when_every_query_is_left_out() -> None:
    assert mean_scores([None]) == MeanScores(0, 0, 0, queries=0, left_out=1)
