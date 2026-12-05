"""The BM25 formula, and the ranking of documents from their word counts."""

import math
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass

from retrieval_service.retrieval_types import RESULTS_PER_SEARCH

K1 = 1.2
B = 0.75


@dataclass(frozen=True)
class DocumentWordCounts:
    """One document's length in words, and its count of each query word it holds."""

    document_id: str
    length: int
    counts: Mapping[str, int]


@dataclass(frozen=True)
class CollectionWordCounts:
    """A collection's totals, and how many of its documents hold each query word."""

    document_count: int
    word_count: int
    documents_holding: Mapping[str, int]


def word_weight(document_count: int, documents_holding_word: int) -> float:
    """The weight of a word: higher when fewer documents of the collection hold it."""
    absent = document_count - documents_holding_word
    return math.log(1 + (absent + 0.5) / (documents_holding_word + 0.5))


def score_document(
    query_words: Iterable[str],
    document: DocumentWordCounts,
    collection: CollectionWordCounts,
) -> float:
    """The BM25 score of one document: the sum over the query's distinct words."""
    mean_length = collection.word_count / collection.document_count
    length_factor = K1 * (1 - B + B * document.length / mean_length)
    word_scores = []
    for word in set(query_words):
        count = document.counts.get(word, 0)
        if count:
            weight = word_weight(
                collection.document_count, collection.documents_holding[word]
            )
            word_scores.append(weight * count * (K1 + 1) / (count + length_factor))
    # fsum gives the same sum in any order of the words, so equal scores stay equal.
    return math.fsum(word_scores)


def rank_by_bm25(
    query_words: Sequence[str],
    documents: Iterable[DocumentWordCounts],
    collection: CollectionWordCounts,
) -> list[tuple[str, float]]:
    """The ids and scores of the documents that hold a query word, best first."""
    wanted = set(query_words)
    scored = [
        (document.document_id, score_document(wanted, document, collection))
        for document in documents
        if any(document.counts.get(word, 0) for word in wanted)
    ]
    scored.sort(key=lambda id_and_score: (-id_and_score[1], id_and_score[0]))
    return scored[:RESULTS_PER_SEARCH]
