"""Rules 24 to 28 and 39: the service's write path, searches and guards."""

import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

import pytest

from retrieval_service.postgres_document_store import PostgresDocumentStore
from retrieval_service.read_numbers import prepare_unit_words
from retrieval_service.retrieval_service import GuardSettings, RetrievalService
from retrieval_service.retrieval_types import (
    Document,
    GuardReport,
    GuardSetting,
    SearchMode,
    SearchRequest,
)
from retrieval_service.service_errors import (
    CollectionNotFoundError,
    EmbedderMismatchError,
    InvalidRequestError,
)
from retrieval_service.split_into_words import split_into_words

UNIT_WORDS = prepare_unit_words(["inch", "cm"], aliases={})


@dataclass
class WordCountEmbedder:
    """A made-up embedder: one number per word of its vocabulary, scaled to unit norm."""

    vocabulary: Sequence[str] = ("monitor", "desk", "lamp")
    model_name: str = "word-count"

    @property
    def vector_length(self) -> int:
        return len(self.vocabulary)

    def embed_query(self, text: str) -> list[float]:
        words = split_into_words(text)
        counts = [float(words.count(word)) for word in self.vocabulary]
        norm = math.sqrt(sum(count * count for count in counts))
        return [count / norm for count in counts] if norm else counts

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        return [self.embed_query(text) for text in texts]


class TaggerOfKnownNames:
    """A made-up name tagger: it tags the names it was given that the query holds."""

    def tag(self, query: str) -> list[str]:
        return [name for name in ("acme", "gracie oaks") if name in query]


def service_over(
    store: PostgresDocumentStore,
    number_guard: GuardSetting = "remove",
    name_guard: GuardSetting = "remove",
    with_tagger: bool = True,
) -> RetrievalService:
    """A service with a collection "c" that holds five monitors and a desk."""
    service = RetrievalService(
        store,
        WordCountEmbedder(),
        GuardSettings(number_guard, name_guard, unit_words=UNIT_WORDS),
        TaggerOfKnownNames() if with_tagger else None,
    )
    service.create_collection("c")
    service.upsert_documents(
        "c",
        [
            Document("a", "acme 15 inch monitor", {"colours": ["black", "grey"]}),
            Document("b", "16 inch monitor monitor"),
            Document("c", "acme 16 inch monitor"),
            Document("d", "15 inch monitor by gracie oaks"),
            Document("e", "38.1 cm monitor", {"panel": "matte"}),
            Document("f", "oak desk"),
        ],
    )
    return service


def ids(service: RetrievalService, query: str, mode: SearchMode = "bm25", **more) -> list:
    request = SearchRequest(query, mode, **more)
    return [result.id for result in service.search("c", request).results]


def test_a_write_or_a_search_on_a_collection_of_another_embedder_is_refused(
    store: PostgresDocumentStore,
) -> None:
    service = service_over(store)
    store.create_collection("other-model", "another-model", vector_length=3)
    store.create_collection("other-length", "word-count", vector_length=4)

    for name in ("other-model", "other-length"):
        with pytest.raises(EmbedderMismatchError):
            service.upsert_documents(name, [Document("a", "monitor")])
        with pytest.raises(EmbedderMismatchError):
            service.delete_documents(name, ["a"])
        with pytest.raises(EmbedderMismatchError):
            service.search(name, SearchRequest("monitor", "bm25"))
        assert store.read_collection(name).document_count == 0


@pytest.mark.parametrize("mode", ["vector", "bm25", "hybrid"])
def test_a_search_returns_the_same_ids_in_the_same_order_when_repeated(
    store: PostgresDocumentStore, mode: SearchMode
) -> None:
    service = service_over(store, number_guard="off")

    first = ids(service, "monitor", mode)

    assert len(first) >= 5
    assert all(ids(service, "monitor", mode) == first for _ in range(3))


def test_each_way_of_searching_ranks_by_its_own_score(
    store: PostgresDocumentStore,
) -> None:
    service = service_over(store, "off", "off")

    # By cosine all five monitors are equal, so they are in order of id, and the desk
    # is last. By words, "b" holds the word twice and the desk has no word of the
    # query. The fusion puts first "a", which is first in both rankings.
    assert ids(service, "monitor", "vector") == ["a", "b", "c", "d", "e", "f"]
    assert "f" not in ids(service, "monitor", "bm25")
    assert ids(service, "monitor", "bm25")[0] == "b"
    fused = service.search("c", SearchRequest("monitor acme", "hybrid", k=1)).results
    assert [(result.id, result.score) for result in fused] == [("a", 2 / 61)]


@pytest.mark.parametrize("mode", ["vector", "bm25", "hybrid"])
def test_each_way_of_searching_applies_the_filter_of_the_request(
    store: PostgresDocumentStore, mode: SearchMode
) -> None:
    service = service_over(store, "off", "off")

    # Without the filter "b" is first by words and "a" by id among equal vectors.
    assert ids(service, "monitor", mode, k=1) != ["e"]
    assert ids(service, "monitor", mode, k=1, filter={"panel": "matte"}) == ["e"]


def test_a_vector_of_another_length_than_the_embedder_says_is_refused(
    store: PostgresDocumentStore,
) -> None:
    service = service_over(store)

    class OneNumberShort(WordCountEmbedder):
        def embed_query(self, text: str) -> list[float]:
            return super().embed_query(text)[:-1]

    short = RetrievalService(store, OneNumberShort(), GuardSettings())

    with pytest.raises(InvalidRequestError, match="2 numbers"):
        short.upsert_documents("c", [Document("new", "lamp")])
    with pytest.raises(InvalidRequestError, match="2 numbers"):
        short.search("c", SearchRequest("monitor", "vector"))
    assert ids(service, "lamp") == []


def test_a_guard_follows_the_settings_unless_the_request_says(
    store: PostgresDocumentStore,
) -> None:
    removing = service_over(store, number_guard="remove", name_guard="off")

    assert ids(removing, "15 inch monitor") == ["a", "d", "e"]
    assert len(ids(removing, "15 inch monitor", number_guard="off")) == 5
    assert ids(removing, "acme monitor", name_guard="remove") == ["a", "c"]
    assert len(ids(removing, "15 inch monitor", number_guard="rank_first")) == 5


def test_with_no_guard_in_the_request_or_the_settings_a_search_removes_nothing(
    store: PostgresDocumentStore,
) -> None:
    service = RetrievalService(
        store,
        WordCountEmbedder(),
        GuardSettings(unit_words=UNIT_WORDS),
        TaggerOfKnownNames(),
    )
    service.create_collection("c")
    service.upsert_documents(
        "c", [Document("a", "acme 15 inch monitor"), Document("b", "16 inch monitor")]
    )

    reply = service.search("c", SearchRequest("acme 15 inch monitor", "vector"))

    assert {result.id for result in reply.results} == {"a", "b"}
    assert reply.guards == GuardReport(numbers=[], names=[])


def test_the_reply_reports_what_the_guards_read_and_how_many_results_did_not_pass(
    store: PostgresDocumentStore,
) -> None:
    service = service_over(store, number_guard="remove", name_guard="rank_first")

    reply = service.search("c", SearchRequest("acme 15 inch monitor", "bm25"))
    long_code = service.search("c", SearchRequest("part w003096809 1.5", "bm25"))

    assert long_code.guards.numbers == ["code 3096809", "bare 1.5"]
    # Of the five monitors, "b" and "c" are 16 inches. Of the three left, "a" is acme.
    assert [result.id for result in reply.results] == ["a", "d", "e"]
    assert reply.guards == GuardReport(
        numbers=["quantity 15"],
        names=["acme"],
        removed_by_number_guard=2,
        ranked_lower_by_name_guard=2,
    )


def test_a_guard_that_is_off_or_has_no_tagger_reads_nothing_and_passes_every_result(
    store: PostgresDocumentStore,
) -> None:
    service = service_over(store, number_guard="off", with_tagger=False)

    reply = service.search("c", SearchRequest("acme 15 inch monitor", "bm25"))

    assert not service.has_name_tagger
    assert len(reply.results) == 5
    assert reply.guards == GuardReport(numbers=[], names=[])


def test_metadata_is_returned_as_it_was_stored_when_the_request_asks_for_it(
    store: PostgresDocumentStore,
) -> None:
    service = service_over(store)

    asked = service.search(
        "c", SearchRequest("acme 15 inch", "bm25", include_metadata=True)
    )
    not_asked = service.search("c", SearchRequest("acme 15 inch", "bm25"))

    assert asked.results[0].metadata == {"colours": ["black", "grey"]}
    assert not_asked.results[0].metadata is None


def test_a_guard_at_rank_first_removes_nothing_and_keeps_the_order_within_each_group(
    store: PostgresDocumentStore,
) -> None:
    service = service_over(store, number_guard="off", name_guard="off")
    as_searched = ids(service, "15 inch monitor")

    by_number = ids(service, "15 inch monitor", number_guard="rank_first")
    by_both = ids(
        service,
        "acme 15 inch monitor",
        number_guard="rank_first",
        name_guard="rank_first",
    )

    passing = [id for id in as_searched if id in ("a", "d", "e")]
    failing = [id for id in as_searched if id in ("b", "c")]
    assert by_number == passing + failing
    # The one result that passes both guards comes first, and none is removed.
    assert by_both[0] == "a"
    assert sorted(by_both) == ["a", "b", "c", "d", "e"]


def test_the_results_are_cut_to_k_after_the_guards(store: PostgresDocumentStore) -> None:
    service = service_over(store)

    assert ids(service, "15 inch monitor", k=2) == ["a", "d"]
    for refused in (SearchRequest("monitor", "bm25", k=101), SearchRequest("", "bm25")):
        with pytest.raises(InvalidRequestError):
            service.search("c", refused)


def test_an_upsert_with_one_document_the_service_does_not_take_writes_nothing(
    store: PostgresDocumentStore,
) -> None:
    service = service_over(store)
    good = Document("new", "lamp")
    # Typed loosely, as a caller's own data may be.
    a_list_in_a_list: Any = [["a"]]
    refused = [
        Document("", "lamp"),
        Document("x", ""),
        Document("x", "lamp", {"nested": a_list_in_a_list}),
        # No word of the embedder's vocabulary, so its vector is all zeros.
        Document("x", "chair"),
    ]

    for document in refused:
        with pytest.raises(InvalidRequestError):
            service.upsert_documents("c", [good, document])

    assert store.read_documents("c", ["new", "x"]) == {}


def test_a_deleted_document_and_a_deleted_collection_are_no_longer_searched(
    store: PostgresDocumentStore,
) -> None:
    service = service_over(store, number_guard="off")

    assert service.delete_documents("c", ["a", "not-there"]) == 1
    assert "a" not in ids(service, "monitor", "hybrid")
    with pytest.raises(InvalidRequestError):
        service.delete_documents("c", [str(n) for n in range(1001)])

    service.delete_collection("c")
    with pytest.raises(CollectionNotFoundError):
        ids(service, "monitor")


def test_a_delete_by_filter_removes_what_passes_and_refuses_an_empty_filter(
    store: PostgresDocumentStore,
) -> None:
    service = service_over(store, number_guard="off")

    assert service.delete_documents_by_filter("c", {"colours": "grey"}) == 1
    assert sorted(ids(service, "monitor")) == ["b", "c", "d", "e"]
    with pytest.raises(InvalidRequestError, match="empty"):
        service.delete_documents_by_filter("c", {})
    assert sorted(ids(service, "monitor desk")) == ["b", "c", "d", "e", "f"]


def test_a_delete_by_filter_is_not_held_to_the_limit_on_ids_in_one_delete(
    store: PostgresDocumentStore,
) -> None:
    service = service_over(store)
    pieces = [Document(f"p{n}", "lamp", {"source": "manual"}) for n in range(1001)]
    service.upsert_documents("c", pieces[:1000])
    service.upsert_documents("c", pieces[1000:])

    assert service.delete_documents_by_filter("c", {"source": "manual"}) == 1001
    assert store.read_collection("c").document_count == 6


def test_a_collection_takes_only_a_name_of_the_allowed_form(
    store: PostgresDocumentStore,
) -> None:
    service = service_over(store)

    service.create_collection("a-name_2")
    for name in ("", "Upper", "-starts-with-a-hyphen", "a" * 64, "has space"):
        with pytest.raises(InvalidRequestError):
            service.create_collection(name)

    assert [c.name for c in service.list_collections()] == ["a-name_2", "c"]
