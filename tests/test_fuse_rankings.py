"""Rules 5 to 7: the fused score, a document in one ranking only, and equal scores."""

import pytest

from retrieval_service.fuse_rankings import fuse_rankings


def test_the_fused_score_is_the_sum_of_one_over_sixty_plus_the_rank() -> None:
    fused = dict(fuse_rankings([["a", "b"], ["b", "a", "c"]]))

    assert fused == {
        "a": pytest.approx(1 / 61 + 1 / 62),
        "b": pytest.approx(1 / 62 + 1 / 61),
        "c": pytest.approx(1 / 63),
    }


def test_a_document_in_one_ranking_only_is_in_the_fused_results() -> None:
    fused = fuse_rankings([["a", "b"], ["a", "only-by-words"]])

    assert [document_id for document_id, _ in fused] == ["a", "b", "only-by-words"]


def test_fused_results_with_equal_scores_are_ordered_by_id() -> None:
    fused = fuse_rankings([["z", "m"], ["a", "m"]])

    assert [document_id for document_id, _ in fused] == ["m", "a", "z"]
