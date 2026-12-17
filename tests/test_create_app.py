"""Rules 29 and 41 and the endpoints: each called in process, every error in one shape."""

from typing import Any

import psycopg
import pytest
from fastapi.testclient import TestClient

from retrieval_service.create_app import create_app
from retrieval_service.postgres_document_store import PostgresDocumentStore
from retrieval_service.retrieval_service import GuardSettings, RetrievalService
from retrieval_service.service_errors import (
    CollectionExistsError,
    CollectionNotFoundError,
)
from tests.test_retrieval_service import WordCountEmbedder, service_over


@pytest.fixture
def client(store: PostgresDocumentStore) -> TestClient:
    """A client of an app whose collection "c" holds five monitors and a desk."""
    return TestClient(create_app(service_over(store)))


def error_of(response: Any) -> tuple[int, str]:
    """The status and the code of an error reply, after a check of its shape."""
    body = response.json()
    assert set(body) == {"error"}
    assert set(body["error"]) == {"code", "message"}
    assert isinstance(body["error"]["message"], str)
    assert body["error"]["message"]
    return response.status_code, body["error"]["code"]


def test_healthz_says_whether_a_name_tagger_is_installed(
    store: PostgresDocumentStore,
) -> None:
    with_tagger = TestClient(create_app(service_over(store)))
    without = TestClient(
        create_app(RetrievalService(store, WordCountEmbedder(), GuardSettings()))
    )

    assert with_tagger.get("/healthz").json() == {"status": "ok", "name_tagger": True}
    assert without.get("/healthz").json() == {"status": "ok", "name_tagger": False}


def test_a_collection_is_created_listed_and_deleted(client: TestClient) -> None:
    created = client.post("/collections", json={"name": "new"})
    listed = client.get("/collections")
    deleted = client.delete("/collections/new")

    new = {
        "name": "new",
        "embedding_model": "word-count",
        "vector_length": 3,
        "document_count": 0,
    }
    assert (created.status_code, created.json()) == (201, new)
    assert listed.status_code == 200
    assert listed.json() == {
        "collections": [{**new, "name": "c", "document_count": 6}, new]
    }
    assert (deleted.status_code, deleted.content) == (204, b"")
    assert [one["name"] for one in client.get("/collections").json()["collections"]] == [
        "c"
    ]


def test_documents_are_upserted_and_deleted_and_an_id_may_hold_a_slash(
    client: TestClient,
) -> None:
    documents = [
        {"id": "lamps/1", "text": "desk lamp", "metadata": {"sizes": [1, 2.5, "big"]}},
        {"id": "a", "text": "lamp"},
    ]

    upserted = client.post("/collections/c/documents", json={"documents": documents})
    search = {"query": "desk lamp", "mode": "bm25", "k": 1, "include_metadata": True}
    stored = client.post("/collections/c/search", json=search).json()["results"][0]
    deleted = client.post(
        "/collections/c/documents/delete", json={"ids": ["lamps/1", "never-stored"]}
    )

    assert (upserted.status_code, upserted.json()) == (200, {"upserted": 2})
    assert {key: stored[key] for key in ("id", "text", "metadata")} == documents[0]
    assert (deleted.status_code, deleted.json()) == (200, {"deleted": 1})


def test_documents_are_deleted_by_a_filter_given_in_place_of_ids(
    client: TestClient,
) -> None:
    path = "/collections/c/documents/delete"

    deleted = client.post(path, json={"filter": {"colours": "grey"}})
    none_pass = client.post(path, json={"filter": {"colours": "pink"}})
    refused = [
        client.post(path, json={"ids": ["b"], "filter": {"panel": "matte"}}),
        client.post(path, json={}),
        client.post(path, json={"filter": {}}),
        client.post(path, json={"ids": ["b"], "filter": None}),
        client.post(path, json={"ids": None, "filter": {"panel": "matte"}}),
    ]
    search = {"query": "monitor", "mode": "bm25"}
    left = client.post("/collections/c/search", json=search).json()["results"]

    assert (deleted.status_code, deleted.json()) == (200, {"deleted": 1})
    assert (none_pass.status_code, none_pass.json()) == (200, {"deleted": 0})
    assert [error_of(reply) for reply in refused] == [(422, "invalid_request")] * 5
    # Document a passed the filter, and no refused request deleted b or e.
    assert sorted(result["id"] for result in left) == ["b", "c", "d", "e"]


def test_a_search_replies_with_the_results_and_the_report_of_the_guards(
    client: TestClient,
) -> None:
    search = {"query": "acme 15 inch monitor", "mode": "bm25", "k": 5}

    reply = client.post("/collections/c/search", json=search)

    assert reply.status_code == 200
    body = reply.json()
    assert [set(result) for result in body["results"]] == [{"id", "score", "text"}]
    assert body["results"][0]["id"] == "a"
    assert body["results"][0]["text"] == "acme 15 inch monitor"
    assert body["guards"] == {
        "numbers": ["quantity 15"],
        "names": ["acme"],
        "removed_by_number_guard": 2,
        "ranked_lower_by_number_guard": 0,
        "removed_by_name_guard": 2,
        "ranked_lower_by_name_guard": 0,
    }


def test_a_search_follows_the_filter_the_guards_and_include_metadata_of_its_body(
    client: TestClient,
) -> None:
    search = {
        "query": "16 inch monitor",
        "mode": "hybrid",
        "filter": {"colours": "grey"},
        "include_metadata": True,
        "number_guard": "rank_first",
        "name_guard": "off",
    }

    body = client.post("/collections/c/search", json=search).json()

    assert [(result["id"], result["metadata"]) for result in body["results"]] == [
        ("a", {"colours": ["black", "grey"]})
    ]
    assert body["guards"]["ranked_lower_by_number_guard"] == 1


@pytest.mark.parametrize(
    ("path", "body"),
    [
        # A body that does not fit the endpoint.
        ("/collections", {}),
        ("/collections", {"name": 5}),
        ("/collections/c/documents", {"documents": [{"id": "a"}]}),
        ("/collections/c/documents", {"documents": [{"id": "a", "text": "t", "x": 1}]}),
        ("/collections/c/documents/delete", {"ids": "a"}),
        ("/collections/c/search", {"query": "monitor"}),
        ("/collections/c/search", {"query": "monitor", "mode": "exact"}),
        ("/collections/c/search", {"query": "monitor", "mode": "bm25", "k": "5"}),
        (
            "/collections/c/search",
            {"query": "monitor", "mode": "bm25", "name_gard": "off"},
        ),
        ("/collections/c/search", {"query": "m", "mode": "bm25", "filter": {"a": [1]}}),
        ("/collections/c/search", {"query": "m", "mode": "bm25", "name_guard": None}),
        # A limit passed.
        ("/collections", {"name": "Not-Lower-Case"}),
        ("/collections/c/documents", {"documents": [{"id": "a", "text": "t"}] * 1001}),
        ("/collections/c/documents/delete", {"ids": ["a"] * 1001}),
        ("/collections/c/search", {"query": "monitor", "mode": "bm25", "k": 101}),
        # An empty text or id, and a metadata value of a kind not held.
        ("/collections/c/documents", {"documents": [{"id": "a", "text": ""}]}),
        ("/collections/c/documents", {"documents": [{"id": "", "text": "t"}]}),
        ("/collections/c/documents/delete", {"ids": ["a", ""]}),
        ("/collections/c/search", {"query": "", "mode": "bm25"}),
        (
            "/collections/c/documents",
            {"documents": [{"id": "a", "text": "t", "metadata": {"size": {"w": 1}}}]},
        ),
        (
            "/collections/c/documents",
            {"documents": [{"id": "a", "text": "t", "metadata": {"size": None}}]},
        ),
    ],
)
def test_a_request_the_service_does_not_take_is_answered_422_invalid_request(
    client: TestClient, path: str, body: dict[str, Any]
) -> None:
    assert error_of(client.post(path, json=body)) == (422, "invalid_request")


def test_a_body_that_is_not_json_is_answered_422_invalid_request(
    client: TestClient,
) -> None:
    reply = client.post(
        "/collections", content=b"{not json", headers={"content-type": "application/json"}
    )

    assert error_of(reply) == (422, "invalid_request")


def test_a_collection_that_does_not_exist_is_answered_404_collection_not_found(
    client: TestClient,
) -> None:
    replies = [
        client.delete("/collections/none"),
        client.post(
            "/collections/none/documents", json={"documents": [{"id": "a", "text": "t"}]}
        ),
        client.post("/collections/none/documents/delete", json={"ids": ["a"]}),
        client.post("/collections/none/documents/delete", json={"filter": {"a": 1}}),
        client.post("/collections/none/search", json={"query": "m", "mode": "bm25"}),
    ]

    assert [error_of(reply) for reply in replies] == [(404, "collection_not_found")] * 5
    assert "'none'" in replies[0].json()["error"]["message"]


def test_a_collection_whose_name_exists_is_answered_409_collection_exists(
    client: TestClient,
) -> None:
    reply = client.post("/collections", json={"name": "c"})

    assert error_of(reply) == (409, "collection_exists")


def test_a_collection_of_another_embedder_is_answered_409_embedder_mismatch(
    client: TestClient, store: PostgresDocumentStore
) -> None:
    store.create_collection("other", "another-model", vector_length=3)

    reply = client.post("/collections/other/search", json={"query": "m", "mode": "bm25"})

    assert error_of(reply) == (409, "embedder_mismatch")


class StoreWithoutPostgres:
    """A made-up store whose every call fails as psycopg does with Postgres down."""

    def __getattr__(self, name: str) -> Any:
        def fail(*args: object) -> None:
            raise psycopg.OperationalError("connection refused: password=secret")

        return fail


def test_a_store_that_cannot_be_reached_is_answered_503_store_unavailable() -> None:
    store: Any = StoreWithoutPostgres()
    client = TestClient(
        create_app(RetrievalService(store, WordCountEmbedder(), GuardSettings()))
    )

    replies = [
        client.get("/collections"),
        client.post("/collections/c/search", json={"query": "m", "mode": "bm25"}),
    ]

    assert [error_of(reply) for reply in replies] == [(503, "store_unavailable")] * 2
    assert "secret" not in replies[0].text


def test_an_error_raised_without_the_name_of_its_collection_still_has_a_message() -> None:
    assert str(CollectionNotFoundError()) == "the collection does not exist"
    assert str(CollectionExistsError()) == "a collection with that name exists"
