"""The load command's function, against the app in process with a made-up embedder."""

from fastapi.testclient import TestClient

from retrieval_service.create_app import create_app
from retrieval_service.postgres_document_store import PostgresDocumentStore
from retrieval_service.retrieval_service import GuardSettings, RetrievalService
from retrieval_service.retrieval_types import Document
from tests.test_retrieval_service import WordCountEmbedder
from wands_example.load import load_documents


def test_documents_are_sent_in_batches_and_a_second_run_replaces_them(
    store: PostgresDocumentStore,
) -> None:
    service = RetrievalService(store, WordCountEmbedder(), GuardSettings())
    client = TestClient(create_app(service))
    documents = [
        Document(str(number), "desk lamp", {"sizes": ["15", "16"]})
        for number in range(1_001)
    ]

    # One request of 1,001 documents would be refused, so a load that ends proves
    # the batches.
    assert load_documents(client, "c", documents) == 1_001
    changed = [Document("0", "monitor", {}), *documents[1:]]
    assert load_documents(client, "c", changed) == 1_001

    (collection,) = client.get("/collections").json()["collections"]
    assert collection["document_count"] == 1_001
    search = {"query": "monitor", "mode": "bm25", "k": 1}
    (result,) = client.post("/collections/c/search", json=search).json()["results"]
    assert result["id"] == "0"
