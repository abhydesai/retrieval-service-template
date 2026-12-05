"""Rules 2 to 4: the BM25 score, the order of the ranking and what is left out."""

import math

import pytest

from retrieval_service.retrieval_types import RESULTS_PER_SEARCH
from retrieval_service.score_bm25 import (
    CollectionWordCounts,
    DocumentWordCounts,
    rank_by_bm25,
)

# Three documents of 4, 6 and 2 words, so the mean length is 4. "red" is in one of them
# and "chair" in two.
COLLECTION = CollectionWordCounts(
    document_count=3, word_count=12, documents_holding={"red": 1, "chair": 2}
)
OF_MEAN_LENGTH = DocumentWordCounts("of-mean-length", 4, {"red": 2, "chair": 1})
LONGER = DocumentWordCounts("longer", 6, {"chair": 1})
WITHOUT_A_QUERY_WORD = DocumentWordCounts("without-a-query-word", 2, {})


def test_the_score_of_a_document_equals_the_formula_worked_by_hand() -> None:
    ranking = rank_by_bm25(["red", "chair"], [OF_MEAN_LENGTH, LONGER], COLLECTION)

    # weight of "red" = ln(1 + 2.5 / 1.5), weight of "chair" = ln(1 + 1.5 / 2.5).
    # At the mean length the length factor is k1, so "red" twice gives 2 * 2.2 / 3.2
    # and "chair" once gives 2.2 / 2.2.
    red_and_chair = math.log(1 + 2.5 / 1.5) * 2 * 2.2 / 3.2 + math.log(1.6)
    # At 6 words the length factor is 1.2 * (0.25 + 0.75 * 6 / 4) = 1.65.
    chair_in_the_longer = math.log(1.6) * 2.2 / (1 + 1.65)
    assert ranking == [
        ("of-mean-length", pytest.approx(red_and_chair)),
        ("longer", pytest.approx(chair_in_the_longer)),
    ]


def test_a_word_twice_in_the_query_is_scored_once() -> None:
    once = rank_by_bm25(["chair"], [LONGER], COLLECTION)

    assert rank_by_bm25(["chair", "chair"], [LONGER], COLLECTION) == once


def test_documents_with_equal_scores_are_ordered_by_id() -> None:
    documents = [
        DocumentWordCounts(document_id, 4, {"chair": 1})
        for document_id in ("b", "c", "a")
    ]
    documents.append(OF_MEAN_LENGTH)

    ranking = rank_by_bm25(["red", "chair"], documents, COLLECTION)

    assert [document_id for document_id, _ in ranking] == [
        "of-mean-length",
        "a",
        "b",
        "c",
    ]


def test_documents_with_the_same_word_scores_in_another_order_are_ordered_by_id() -> None:
    collection = CollectionWordCounts(
        document_count=6,
        word_count=36,
        documents_holding={"red": 6, "oak": 6, "chair": 6},
    )
    counts_in_every_order = [
        (1, 2, 3),
        (1, 3, 2),
        (2, 1, 3),
        (2, 3, 1),
        (3, 1, 2),
        (3, 2, 1),
    ]
    documents = [
        DocumentWordCounts(str(number), 6, dict(zip(("red", "oak", "chair"), counts)))
        for number, counts in enumerate(counts_in_every_order)
    ]

    ranking = rank_by_bm25(["red", "oak", "chair"], reversed(documents), collection)

    assert [document_id for document_id, _ in ranking] == ["0", "1", "2", "3", "4", "5"]


def test_a_document_that_holds_no_word_of_the_query_is_not_in_the_ranking() -> None:
    documents = [WITHOUT_A_QUERY_WORD, DocumentWordCounts("other-word", 2, {"desk": 3})]

    assert rank_by_bm25(["red", "chair"], documents, COLLECTION) == []


def test_the_ranking_keeps_the_first_results_up_to_the_limit_of_one_search() -> None:
    documents = [
        DocumentWordCounts(f"{number:03}", 4, {"chair": 1})
        for number in range(RESULTS_PER_SEARCH + 5)
    ]
    collection = CollectionWordCounts(
        document_count=200, word_count=800, documents_holding={"chair": 105}
    )

    ranking = rank_by_bm25(["chair"], reversed(documents), collection)

    assert [document_id for document_id, _ in ranking] == [
        f"{number:03}" for number in range(RESULTS_PER_SEARCH)
    ]
