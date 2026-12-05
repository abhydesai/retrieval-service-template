"""The store's collections, against Postgres."""

import pytest

from retrieval_service.postgres_document_store import PostgresDocumentStore
from retrieval_service.retrieval_types import Collection
from retrieval_service.service_errors import (
    CollectionExistsError,
    CollectionNotFoundError,
)


def test_a_collection_is_created_once_and_listed_by_name(
    store: PostgresDocumentStore,
) -> None:
    store.create_collection("b", "a-model", vector_length=2)
    store.create_collection("a", "another-model", vector_length=3)

    with pytest.raises(CollectionExistsError):
        store.create_collection("b", "another-model", vector_length=3)

    assert store.read_collection("b") == Collection("b", "a-model", 2, document_count=0)
    assert [collection.name for collection in store.list_collections()] == ["a", "b"]


def test_a_deleted_collection_is_gone_and_its_name_can_be_used_again(
    store: PostgresDocumentStore,
) -> None:
    store.create_collection("a", "a-model", vector_length=2)

    store.delete_collection("a")

    assert store.list_collections() == []
    store.create_collection("a", "another-model", vector_length=3)
    assert store.read_collection("a").vector_length == 3


def test_reading_or_deleting_a_missing_collection_says_it_is_not_found(
    store: PostgresDocumentStore,
) -> None:
    with pytest.raises(CollectionNotFoundError):
        store.read_collection("none")
    with pytest.raises(CollectionNotFoundError):
        store.delete_collection("none")
