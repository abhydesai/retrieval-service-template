"""The interfaces of the parts a user of the template replaces."""

from collections.abc import Mapping, Sequence
from typing import Protocol

from retrieval_service.retrieval_types import (
    Collection,
    Document,
    DocumentToStore,
    MetadataScalar,
)
from retrieval_service.score_bm25 import CollectionWordCounts, DocumentWordCounts


class Embedder(Protocol):
    """Turns texts into vectors of one length."""

    @property
    def model_name(self) -> str:
        """The name of the model, which a collection records."""
        ...

    @property
    def vector_length(self) -> int:
        """How many numbers each vector holds."""
        ...

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        """One vector of unit norm per text, in the order of the texts."""
        ...

    def embed_query(self, text: str) -> list[float]:
        """The vector of a query, of unit norm."""
        ...


class NameTagger(Protocol):
    """Finds the names in a query."""

    def tag(self, query: str) -> list[str]:
        """The names in a query, each as it is written there."""
        ...


class DocumentStore(Protocol):
    """Holds the collections and their documents, and gives the searches their reads.

    A method that names a collection raises `CollectionNotFoundError` when it does not
    exist.
    """

    def create_collection(
        self, name: str, embedding_model: str, vector_length: int
    ) -> Collection:
        """Raises `CollectionExistsError` when the name is taken."""
        ...

    def list_collections(self) -> list[Collection]:
        """Every collection, ordered by name."""
        ...

    def read_collection(self, name: str) -> Collection:
        """One collection by its name."""
        ...

    def delete_collection(self, name: str) -> None:
        """Delete a collection with its documents and word counts."""
        ...

    def upsert_documents(
        self, collection_name: str, documents: Sequence[DocumentToStore]
    ) -> int:
        """Writes all the documents or none, and returns how many it wrote."""
        ...

    def delete_documents(self, collection_name: str, ids: Sequence[str]) -> int:
        """Returns how many of the ids existed."""
        ...

    def delete_documents_by_filter(
        self, collection_name: str, filter: Mapping[str, MetadataScalar]
    ) -> int:
        """Deletes every document that passes the filter, and returns how many.

        An empty filter passes every document. The service refuses one before the call.
        """
        ...

    def nearest_documents(
        self,
        collection_name: str,
        vector: Sequence[float],
        filter: Mapping[str, MetadataScalar],
    ) -> list[tuple[str, float]]:
        """The ids and scores of the documents nearest to a vector, best first."""
        ...

    def read_word_counts(
        self,
        collection_name: str,
        query_words: Sequence[str],
        filter: Mapping[str, MetadataScalar],
    ) -> tuple[list[DocumentWordCounts], CollectionWordCounts]:
        """The counts BM25 needs, for the documents that hold a word of the query."""
        ...

    def read_documents(
        self, collection_name: str, ids: Sequence[str]
    ) -> dict[str, Document]:
        """The documents with the given ids that exist, by id."""
        ...
