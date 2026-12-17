"""The app the server runs, built over made-up parts. No test loads a model."""

from pathlib import Path

from fastapi.testclient import TestClient

from retrieval_service.service_settings import read_settings
from retrieval_service.start_server import create_app_over
from tests.test_retrieval_service import TaggerOfKnownNames, WordCountEmbedder

EXAMPLE_SETTINGS = Path(__file__).parent.parent / "retrieval.example.toml"


def test_the_app_writes_and_searches_with_the_parts_it_was_given(
    database_url: str,
) -> None:
    settings = read_settings(EXAMPLE_SETTINGS)
    app = create_app_over(
        settings, database_url, WordCountEmbedder(), TaggerOfKnownNames()
    )

    with TestClient(app) as client:
        assert client.get("/healthz").json() == {"status": "ok", "name_tagger": True}
        client.post("/collections", json={"name": "c"})
        client.post(
            "/collections/c/documents",
            json={
                "documents": [
                    {"id": "a", "text": "acme monitor"},
                    {"id": "b", "text": "monitor"},
                ]
            },
        )
        search = {"query": "acme monitor", "mode": "vector"}
        unguarded = client.post("/collections/c/search", json=search).json()
        reply = client.post(
            "/collections/c/search", json={**search, "name_guard": "remove"}
        ).json()

    # The example settings turn no guard on, so both monitors are returned.
    assert {result["id"] for result in unguarded["results"]} == {"a", "b"}
    assert unguarded["guards"]["names"] == []
    # The name guard, turned on in the request, removes the monitor that is not Acme's.
    assert [result["id"] for result in reply["results"]] == ["a"]
    assert reply["guards"]["names"] == ["acme"]


def test_with_no_name_tagger_healthz_says_so(database_url: str) -> None:
    settings = read_settings(EXAMPLE_SETTINGS)
    app = create_app_over(settings, database_url, WordCountEmbedder(), None)

    with TestClient(app) as client:
        assert client.get("/healthz").json() == {"status": "ok", "name_tagger": False}


def test_the_store_is_closed_when_the_server_stops(database_url: str) -> None:
    settings = read_settings(EXAMPLE_SETTINGS)
    app = create_app_over(settings, database_url, WordCountEmbedder(), None)

    with TestClient(app) as client:
        assert client.get("/collections").status_code == 200

    # A closed pool gives no connection, which the app answers as it does a Postgres
    # that cannot be reached. A client outside `with` does not start the app again.
    reply = TestClient(app).get("/collections")
    assert reply.status_code == 503
    assert reply.json()["error"]["code"] == "store_unavailable"
