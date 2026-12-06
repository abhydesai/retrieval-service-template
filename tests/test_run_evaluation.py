"""Rule 38 and the evaluation's run: the load, the means and the guards' comparisons."""

import zlib
from collections.abc import Sequence

import pytest

from retrieval_service.evaluation.render_report import render_report
from retrieval_service.evaluation.run_evaluation import (
    WAYS,
    DataSet,
    load_data_set,
    run_evaluation,
)
from retrieval_service.postgres_document_store import PostgresDocumentStore
from retrieval_service.retrieval_service import GuardSettings, RetrievalService
from retrieval_service.retrieval_types import Document
from retrieval_service.split_into_words import split_into_words
from tests.test_retrieval_service import (
    UNIT_WORDS,
    TaggerOfKnownNames,
    WordCountEmbedder,
)
from wands_example.read_wands import (
    MINI_SET_FOLDER,
    read_documents,
    read_grades,
    read_queries,
)

MONITORS = DataSet(
    documents=[
        Document("a", "acme 15 inch monitor"),
        Document("b", "16 inch monitor monitor"),
        Document("c", "acme 16 inch monitor"),
        Document("d", "15 inch monitor by gracie oaks"),
        Document("e", "38.1 cm monitor"),
        Document("f", "oak desk"),
        # Holds the words of the name "gracie oaks", but not together and in order.
        Document("g", "oaks desk by gracie"),
    ],
    queries={
        "sized": "15 inch monitor",
        "named": "gracie oaks desk",
        "desk": "desk",
        "lamp": "lamp",
    },
    grades={
        "sized": {"a": 2, "d": 2, "e": 1, "b": 0, "c": 0},
        "named": {"d": 2, "g": 0},
        "desk": {"f": 2},
        # No label above grade 0, so no ranking can score on it.
        "lamp": {"f": 0},
    },
)


class HashedWordEmbedder:
    """A made-up embedder for any text: each word adds 1 at a place its checksum picks."""

    model_name = "hashed-words"
    vector_length = 16

    def embed_query(self, text: str) -> list[float]:
        counts = [0.0] * self.vector_length
        for word in split_into_words(text):
            counts[zlib.crc32(word.encode()) % self.vector_length] += 1
        return counts

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        return [self.embed_query(text) for text in texts]


def monitor_service(
    store: PostgresDocumentStore, with_tagger: bool = True
) -> RetrievalService:
    service = RetrievalService(
        store,
        WordCountEmbedder(),
        GuardSettings(unit_words=UNIT_WORDS),
        TaggerOfKnownNames() if with_tagger else None,
    )
    load_data_set(service, "c", MONITORS.documents)
    return service


def test_the_evaluation_on_the_mini_set_runs_to_the_end_and_reports_all_three_ways(
    store: PostgresDocumentStore,
) -> None:
    service = RetrievalService(store, HashedWordEmbedder(), GuardSettings())
    mini_set = DataSet(
        read_documents(MINI_SET_FOLDER),
        read_queries(MINI_SET_FOLDER),
        read_grades(MINI_SET_FOLDER),
    )

    load_data_set(service, "mini", mini_set.documents)
    report = run_evaluation(service, "mini", mini_set)

    assert tuple(report.means) == WAYS
    for means in report.means.values():
        assert means.queries + means.left_out == len(mini_set.queries)
        assert means.ndcg > 0
    assert len(report.differences) == 3
    text = render_report(report)
    assert all(f"| {way} |" in text for way in WAYS)


def test_a_query_with_no_label_above_grade_0_is_left_out_and_counted(
    store: PostgresDocumentStore,
) -> None:
    report = run_evaluation(monitor_service(store), "c", MONITORS)

    for means in report.means.values():
        assert (means.queries, means.left_out) == (3, 1)


def test_the_number_guard_is_compared_on_the_queries_in_which_it_reads_a_number(
    store: PostgresDocumentStore,
) -> None:
    report = run_evaluation(monitor_service(store), "c", MONITORS)

    by_setting = report.number_guard.means
    assert report.number_guard.queries == 1
    # Of the five monitors, a, d and e hold 15 inches, e as 38.1 cm.
    assert by_setting["remove"]["bm25"].labelled_share == pytest.approx(0.3)
    assert by_setting["off"]["bm25"].labelled_share == pytest.approx(0.5)
    assert by_setting["rank_first"]["bm25"].labelled_share == pytest.approx(0.5)
    assert by_setting["rank_first"]["bm25"].ndcg == pytest.approx(1)
    assert by_setting["off"]["bm25"].ndcg < 1


def test_the_name_guard_is_compared_only_when_a_name_tagger_is_installed(
    store: PostgresDocumentStore,
) -> None:
    with_tagger = run_evaluation(monitor_service(store), "c", MONITORS)
    without = run_evaluation(monitor_service(store, with_tagger=False), "c", MONITORS)

    assert without.name_guard is None
    assert with_tagger.name_guard is not None
    assert with_tagger.name_guard.queries == 1
    # By words g comes first, then d, then f. Only d holds the name.
    by_setting = with_tagger.name_guard.means
    assert by_setting["remove"]["bm25"].labelled_share == pytest.approx(0.1)
    assert by_setting["rank_first"]["bm25"].labelled_share == pytest.approx(0.2)
    assert by_setting["off"]["bm25"].labelled_share == pytest.approx(0.2)
    assert by_setting["rank_first"]["bm25"].ndcg == pytest.approx(1)
    assert by_setting["off"]["bm25"].ndcg < 1
    assert "name guard" in render_report(with_tagger)
    assert "name guard" not in render_report(without)


def test_the_load_deletes_a_collection_of_the_name_first(
    store: PostgresDocumentStore,
) -> None:
    service = monitor_service(store)

    load_data_set(service, "c", [Document("only", "desk lamp")])

    (collection,) = service.list_collections()
    assert collection.document_count == 1
