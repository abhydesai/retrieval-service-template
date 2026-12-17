"""The service object: the write path, the three searches and the guards."""

import re
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field, replace

from retrieval_service.fuse_rankings import fuse_rankings
from retrieval_service.name_guard import text_holds_every_name
from retrieval_service.number_guard import text_holds_every_number
from retrieval_service.read_numbers import NumberRead, UnitWord, read_numbers
from retrieval_service.retrieval_types import (
    RESULTS_PER_SEARCH,
    Collection,
    Document,
    DocumentToStore,
    GuardReport,
    GuardSetting,
    MetadataScalar,
    SearchReply,
    SearchRequest,
    SearchResult,
)
from retrieval_service.score_bm25 import rank_by_bm25
from retrieval_service.service_errors import EmbedderMismatchError, InvalidRequestError
from retrieval_service.split_into_words import split_into_words
from retrieval_service.swap_points import DocumentStore, Embedder, NameTagger

# How many documents one upsert, and how many ids one delete, may hold.
MOST_IN_ONE_REQUEST = 1000
COLLECTION_NAME = re.compile(r"[a-z0-9][a-z0-9_-]{0,62}")


@dataclass(frozen=True)
class GuardSettings:
    """What each guard does when a request does not say, and how numbers are read."""

    number_guard: GuardSetting = "remove"
    name_guard: GuardSetting = "remove"
    unit_tolerance: float = 0.01
    unit_words: Mapping[str, UnitWord] = field(default_factory=dict)


class RetrievalService:
    """Stores documents in collections and searches them."""

    def __init__(
        self,
        store: DocumentStore,
        embedder: Embedder,
        guards: GuardSettings,
        name_tagger: NameTagger | None = None,
    ) -> None:
        self._store = store
        self._embedder = embedder
        self._guards = guards
        self._name_tagger = name_tagger

    @property
    def has_name_tagger(self) -> bool:
        """Whether a name tagger is installed. Without one the name guard does nothing."""
        return self._name_tagger is not None

    def create_collection(self, name: str) -> Collection:
        """Create an empty collection for the vectors of the running embedder."""
        if not COLLECTION_NAME.fullmatch(name):
            raise InvalidRequestError(
                "a collection's name is lower-case letters, digits, '-' and '_',"
                " starts with a letter or digit, and has at most 63 characters"
            )
        return self._store.create_collection(
            name, self._embedder.model_name, self._embedder.vector_length
        )

    def list_collections(self) -> list[Collection]:
        """Every collection, ordered by name."""
        return self._store.list_collections()

    def delete_collection(self, name: str) -> None:
        """Delete a collection with its documents."""
        self._store.delete_collection(name)

    def upsert_documents(
        self, collection_name: str, documents: Sequence[Document]
    ) -> int:
        """Write documents, replacing the ones whose id exists. All or none."""
        _check_count(len(documents), "documents")
        for document in documents:
            _check_document(document)
        self._check_embedder(collection_name)
        vectors = self._embedder.embed_documents([d.text for d in documents])
        for document, vector in zip(documents, vectors, strict=True):
            _check_vector(
                vector,
                self._embedder.vector_length,
                f"the text of document {document.id!r}",
            )
        return self._store.upsert_documents(
            collection_name,
            [
                DocumentToStore(
                    document, vector, Counter(split_into_words(document.text))
                )
                for document, vector in zip(documents, vectors, strict=True)
            ],
        )

    def delete_documents(self, collection_name: str, ids: Sequence[str]) -> int:
        """Delete documents by id, and return how many existed."""
        _check_count(len(ids), "ids")
        if not all(ids):
            raise InvalidRequestError("an id to delete is empty")
        self._check_embedder(collection_name)
        return self._store.delete_documents(collection_name, ids)

    def delete_documents_by_filter(
        self, collection_name: str, filter: Mapping[str, MetadataScalar]
    ) -> int:
        """Delete the documents that pass a filter, and return how many there were."""
        # An empty filter would pass every document. However many documents a filter
        # passes, they are deleted: the limit on one request is for a list of ids.
        if not filter:
            raise InvalidRequestError(
                "the filter to delete by is empty; to remove every document, delete"
                " the collection"
            )
        self._check_embedder(collection_name)
        return self._store.delete_documents_by_filter(collection_name, filter)

    def search(self, collection_name: str, request: SearchRequest) -> SearchReply:
        """Search a collection in the way the request names, and apply the guards."""
        if not request.query:
            raise InvalidRequestError("the query is empty")
        if not 1 <= request.k <= RESULTS_PER_SEARCH:
            raise InvalidRequestError(f"k is from 1 to {RESULTS_PER_SEARCH}")
        self._check_embedder(collection_name)
        ranking = self._rank(collection_name, request)
        documents = self._store.read_documents(collection_name, [id for id, _ in ranking])
        # A document deleted since it was ranked is left out.
        results = [
            SearchResult(id, score, documents[id].text, documents[id].metadata)
            for id, score in ranking
            if id in documents
        ]
        results, report = self._apply_guards(request, results)
        if not request.include_metadata:
            results = [replace(result, metadata=None) for result in results]
        return SearchReply(results[: request.k], report)

    def _check_embedder(self, collection_name: str) -> None:
        collection = self._store.read_collection(collection_name)
        made_with = (collection.embedding_model, collection.vector_length)
        running = (self._embedder.model_name, self._embedder.vector_length)
        if made_with != running:
            raise EmbedderMismatchError(
                f"the collection {collection_name!r} was made with {made_with[0]!r} and"
                f" vectors of {made_with[1]} numbers, and the running embedder is"
                f" {running[0]!r} with {running[1]}"
            )

    def _rank(
        self, collection_name: str, request: SearchRequest
    ) -> list[tuple[str, float]]:
        """The ids and scores of up to 100 documents, or of the fusion of two rankings."""
        by_vector: list[tuple[str, float]] = []
        by_words: list[tuple[str, float]] = []
        if request.mode in ("vector", "hybrid"):
            vector = self._embedder.embed_query(request.query)
            _check_vector(vector, self._embedder.vector_length, "the query")
            by_vector = self._store.nearest_documents(
                collection_name, vector, request.filter
            )
        if request.mode in ("bm25", "hybrid"):
            words = split_into_words(request.query)
            by_words = rank_by_bm25(
                words,
                *self._store.read_word_counts(collection_name, words, request.filter),
            )
        if request.mode == "vector":
            return by_vector
        if request.mode == "bm25":
            return by_words
        return fuse_rankings([[id for id, _ in by_vector], [id for id, _ in by_words]])

    def _apply_guards(
        self, request: SearchRequest, results: list[SearchResult]
    ) -> tuple[list[SearchResult], GuardReport]:
        """The number guard, then the name guard. A guard that is off reads nothing."""
        # The guards are as good as the reading of numbers and the tagging of names,
        # which do not cover every way either is written (see `read_numbers.py`). A
        # result is sometimes passed or failed wrongly, and that is accepted.
        number_guard = request.number_guard or self._guards.number_guard
        name_guard = request.name_guard or self._guards.name_guard
        unit_words = self._guards.unit_words
        numbers: list[NumberRead] = []
        names: list[str] = []
        if number_guard != "off":
            numbers = read_numbers(request.query, unit_words)
        if name_guard != "off" and self._name_tagger:
            names = self._name_tagger.tag(request.query)

        results, without_number = _apply_guard(
            results,
            number_guard,
            lambda text: text_holds_every_number(
                numbers, text, unit_words, self._guards.unit_tolerance
            ),
        )
        # Run second on what the number guard left. With both guards at `rank_first`
        # the results that pass both therefore come first.
        results, without_name = _apply_guard(
            results, name_guard, lambda text: text_holds_every_name(names, text)
        )
        return results, GuardReport(
            numbers=[_as_reported(number) for number in numbers],
            names=names,
            removed_by_number_guard=without_number if number_guard == "remove" else 0,
            ranked_lower_by_number_guard=(
                without_number if number_guard == "rank_first" else 0
            ),
            removed_by_name_guard=without_name if name_guard == "remove" else 0,
            ranked_lower_by_name_guard=without_name if name_guard == "rank_first" else 0,
        )


def _apply_guard(
    results: list[SearchResult], setting: GuardSetting, passes: Callable[[str], bool]
) -> tuple[list[SearchResult], int]:
    """The results after one guard, and how many did not pass it."""
    if setting == "off":
        return results, 0
    passing: list[SearchResult] = []
    failing: list[SearchResult] = []
    for result in results:
        (passing if passes(result.text) else failing).append(result)
    if setting == "remove":
        return passing, len(failing)
    # `rank_first`: each of the two groups keeps the order the search gave.
    return passing + failing, len(failing)


def _as_reported(number: NumberRead) -> str:
    """A number of the query as the reply shows it, such as "quantity 15"."""
    # A whole number is shown without a point, and no value is rounded.
    value = number.value
    return f"{number.kind} {int(value) if value.is_integer() else value}"


def _check_count(count: int, what: str) -> None:
    if count > MOST_IN_ONE_REQUEST:
        raise InvalidRequestError(
            f"one request holds at most {MOST_IN_ONE_REQUEST} {what}"
        )


def _check_document(document: Document) -> None:
    # The checks the spec names, and no others. A document that passes them and that
    # Postgres refuses, such as a text with a zero byte or a number that is not
    # finite, fails the whole upsert with the database's error.
    if not document.id or not document.text:
        raise InvalidRequestError("a document needs an id and a text that are not empty")
    for key, value in document.metadata.items():
        values = value if isinstance(value, list) else [value]
        if not key or not all(
            isinstance(one, str | int | float | bool) for one in values
        ):
            raise InvalidRequestError(
                f"document {document.id!r} has metadata the service does not hold:"
                " a key is a text that is not empty, and a value is a text, a number,"
                " true or false, or a list of those"
            )


def _check_vector(vector: Sequence[float], length: int, of_what: str) -> None:
    if len(vector) != length:
        raise InvalidRequestError(
            f"the embedder gave a vector of {len(vector)} numbers for {of_what}, and"
            f" says its vectors hold {length}"
        )
    # Cosine is not defined for a vector of all zeros.
    if not any(vector):
        raise InvalidRequestError(
            f"the embedder gave a vector of all zeros for {of_what}"
        )
