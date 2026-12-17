"""Rules 16 to 23 and 40: the store's writes and reads, against Postgres."""

from collections import Counter

import psycopg
import pytest

from retrieval_service.postgres_document_store import PostgresDocumentStore
from retrieval_service.retrieval_types import (
    Document,
    DocumentToStore,
    MetadataValue,
)
from retrieval_service.score_bm25 import rank_by_bm25
from retrieval_service.service_errors import (
    CollectionExistsError,
    CollectionNotFoundError,
)
from retrieval_service.split_into_words import split_into_words
from retrieval_service.swap_points import DocumentStore

EAST = [1.0, 0.0]
NORTH = [0.0, 1.0]
NORTH_EAST = [0.6, 0.8]


def to_store(
    id: str,
    text: str,
    vector: list[float] = EAST,
    metadata: dict[str, MetadataValue] | None = None,
) -> DocumentToStore:
    """A document with the word counts the write path would make from its text."""
    document = Document(id, text, metadata or {})
    return DocumentToStore(document, vector, Counter(split_into_words(text)))


def store_with(store: DocumentStore, name: str, *documents: DocumentToStore) -> None:
    # Typed as the interface, so the type check holds the Postgres store to it.
    store.create_collection(name, "a-model", vector_length=2)
    store.upsert_documents(name, documents)


def bm25_scores(store: DocumentStore, name: str, query: str) -> list[tuple[str, float]]:
    words = split_into_words(query)
    return rank_by_bm25(words, *store.read_word_counts(name, words, {}))


def test_an_upsert_of_an_id_that_exists_replaces_everything_of_the_document(
    store: PostgresDocumentStore,
) -> None:
    store_with(store, "c", to_store("a", "oak desk", EAST, {"colour": "brown"}))

    store.upsert_documents("c", [to_store("a", "pine shelf", NORTH, {"size": 2})])

    assert store.read_documents("c", ["a"]) == {
        "a": Document("a", "pine shelf", {"size": 2})
    }
    assert store.nearest_documents("c", NORTH, {}) == [("a", 1.0)]
    assert bm25_scores(store, "c", "oak desk") == []
    assert [id for id, _ in bm25_scores(store, "c", "pine")] == ["a"]
    assert store.read_collection("c").document_count == 1


def test_an_upsert_writes_nothing_when_the_database_refuses_one_document(
    store: PostgresDocumentStore,
) -> None:
    store_with(store, "c", to_store("kept", "oak desk"))
    # Postgres holds no text with a zero byte, so the second insert fails.
    batch = [to_store("kept", "pine shelf"), to_store("bad", "oak\x00desk")]

    with pytest.raises(psycopg.DataError):
        store.upsert_documents("c", batch)

    assert store.read_documents("c", ["kept", "bad"]) == {
        "kept": Document("kept", "oak desk")
    }
    assert [id for id, _ in bm25_scores(store, "c", "oak pine")] == ["kept"]
    assert store.read_collection("c").document_count == 1


def test_an_upsert_with_a_vector_of_another_length_writes_nothing(
    store: PostgresDocumentStore,
) -> None:
    store_with(store, "c")
    batch = [to_store("a", "oak desk"), to_store("b", "pine shelf", [1.0, 0.0, 0.0])]
    # The invalid document is refused also when a later one with its id is valid.
    replaced = [to_store("a", "oak desk", [1.0, 0.0, 0.0]), to_store("a", "oak desk")]

    for refused in (batch, replaced):
        with pytest.raises(ValueError, match="length 3"):
            store.upsert_documents("c", refused)

    assert store.read_documents("c", ["a", "b"]) == {}


def test_after_a_delete_every_bm25_score_equals_a_collection_that_never_held_it(
    store: PostgresDocumentStore,
) -> None:
    kept = [to_store("a", "oak desk with oak legs"), to_store("b", "pine desk")]
    store_with(store, "with-delete", *kept, to_store("gone", "oak oak oak shelf"))
    store_with(store, "never-held", *kept)

    assert store.delete_documents("with-delete", ["gone", "not-there"]) == 1

    scores = bm25_scores(store, "with-delete", "oak desk shelf")
    assert scores == bm25_scores(store, "never-held", "oak desk shelf")
    assert [id for id, _ in scores] == ["a", "b"]


def test_a_delete_by_filter_removes_the_documents_that_pass_and_no_other(
    store: PostgresDocumentStore,
) -> None:
    kept = [
        to_store("a", "oak desk with oak legs", metadata={"source": "other"}),
        to_store("b", "pine desk"),
        to_store("c", "oak shelf", metadata={"source": "manual-2", "part": 1}),
        # Passes one key of the filter and not the other.
        to_store("f", "pine legs", metadata={"source": "manual", "part": 2}),
    ]
    gone = [
        to_store("d", "oak oak oak shelf", metadata={"source": "manual", "part": 1}),
        to_store("e", "pine shelf", metadata={"source": ["manual", "index"], "part": 1}),
    ]
    store_with(store, "with-delete", *kept, *gone)
    store_with(store, "never-held", *kept)
    # A document of another collection that passes the filter stays.
    store_with(store, "other", gone[0])

    assert store.delete_documents_by_filter("with-delete", {"source": "none"}) == 0
    deleted = store.delete_documents_by_filter(
        "with-delete", {"source": "manual", "part": 1}
    )

    assert deleted == 2
    assert set(store.read_documents("with-delete", ["a", "b", "c", "d", "e", "f"])) == {
        "a",
        "b",
        "c",
        "f",
    }
    assert set(store.read_documents("other", ["d"])) == {"d"}
    # Rule 18: the scores are those of a collection that never held the two.
    scores = bm25_scores(store, "with-delete", "oak desk shelf pine")
    assert scores == bm25_scores(store, "never-held", "oak desk shelf pine")
    # Rule 19: a "oak desk with oak legs", b "pine desk", c "oak shelf" and
    # f "pine legs" are left.
    _, collection = store.read_word_counts("with-delete", ["oak"], {})
    assert (collection.document_count, collection.word_count) == (4, 11)
    assert store.read_collection("with-delete").document_count == 4


def test_after_upserts_and_deletes_the_totals_equal_the_totals_counted(
    store: PostgresDocumentStore,
) -> None:
    store_with(store, "c", to_store("a", "one two three"), to_store("b", "four"))
    store.upsert_documents("c", [to_store("a", "one"), to_store("c", "five six")])
    store.delete_documents("c", ["b"])
    # One request with an id twice keeps the last one.
    store.upsert_documents("c", [to_store("d", "seven"), to_store("d", "eight nine")])

    _, collection = store.read_word_counts("c", ["one"], {})

    # The documents are now a "one", c "five six" and d "eight nine".
    assert (collection.document_count, collection.word_count) == (3, 5)
    assert store.read_collection("c").document_count == 3


def test_vector_search_orders_by_cosine_and_breaks_ties_by_id(
    store: PostgresDocumentStore,
) -> None:
    store_with(
        store,
        "c",
        to_store("far", "x", NORTH),
        to_store("near-b", "x", EAST),
        to_store("near-a", "x", EAST),
        to_store("between", "x", NORTH_EAST),
    )

    results = store.nearest_documents("c", EAST, {})

    assert [id for id, _ in results] == ["near-a", "near-b", "between", "far"]
    assert [score for _, score in results] == pytest.approx([1.0, 1.0, 0.6, 0.0])


def test_a_filter_matches_an_equal_value_and_a_list_that_holds_it_and_no_other(
    store: PostgresDocumentStore,
) -> None:
    store_with(
        store,
        "c",
        to_store("equal", "oak", metadata={"drawers": 5}),
        to_store("in-list", "oak", metadata={"drawers": [3, 5]}),
        to_store("text-5", "oak", metadata={"drawers": "5"}),
        to_store("other-number", "oak", metadata={"drawers": 6}),
        to_store("other-key", "oak", metadata={"shelves": 5}),
    )

    by_vector = store.nearest_documents("c", EAST, {"drawers": 5})
    by_words, collection = store.read_word_counts("c", ["oak"], {"drawers": 5})

    assert {id for id, _ in by_vector} == {"equal", "in-list"}
    assert {document.document_id for document in by_words} == {"equal", "in-list"}
    # The collection's counts cover every document, whatever the filter.
    assert collection == store.read_word_counts("c", ["oak"], {})[1]
    assert collection.documents_holding == {"oak": 5}


def test_the_filter_is_applied_before_the_cut_to_100(
    store: PostgresDocumentStore,
) -> None:
    nearer = [to_store(f"nearer-{n}", "x", EAST) for n in range(101)]
    passing = [to_store(f"passing-{n}", "x", NORTH, {"tag": "wanted"}) for n in range(3)]
    store_with(store, "c", *nearer, *passing)

    results = store.nearest_documents("c", EAST, {"tag": "wanted"})

    assert len(store.nearest_documents("c", EAST, {})) == 100
    assert [id for id, _ in results] == ["passing-0", "passing-1", "passing-2"]


def test_two_collections_of_different_vector_lengths_are_searched_without_error(
    store: PostgresDocumentStore,
) -> None:
    store_with(store, "two", to_store("a", "x", EAST))
    store.create_collection("three", "another-model", vector_length=3)
    store.upsert_documents("three", [to_store("a", "x", [0.0, 0.0, 1.0])])

    assert store.nearest_documents("two", EAST, {}) == [("a", 1.0)]
    assert store.nearest_documents("three", [0.0, 0.0, 1.0], {}) == [("a", 1.0)]


def test_a_collection_is_created_once_listed_and_deleted_with_its_documents(
    store: PostgresDocumentStore,
) -> None:
    store_with(store, "b", to_store("a", "oak desk"))
    store.create_collection("a", "a-model", vector_length=2)

    with pytest.raises(CollectionExistsError):
        store.create_collection("b", "a-model", vector_length=2)
    assert [(c.name, c.document_count) for c in store.list_collections()] == [
        ("a", 0),
        ("b", 1),
    ]

    store.delete_collection("b")
    store.create_collection("b", "a-model", vector_length=2)

    assert store.read_documents("b", ["a"]) == {}
    assert bm25_scores(store, "b", "oak") == []


def test_every_method_that_names_a_missing_collection_says_it_is_not_found(
    store: PostgresDocumentStore,
) -> None:
    calls = [
        lambda: store.read_collection("none"),
        lambda: store.delete_collection("none"),
        lambda: store.upsert_documents("none", [to_store("a", "x")]),
        lambda: store.delete_documents("none", ["a"]),
        lambda: store.delete_documents_by_filter("none", {"a": 1}),
        lambda: store.nearest_documents("none", EAST, {}),
        lambda: store.read_word_counts("none", ["x"], {}),
        lambda: store.read_documents("none", ["a"]),
    ]

    for call in calls:
        with pytest.raises(CollectionNotFoundError):
            call()
