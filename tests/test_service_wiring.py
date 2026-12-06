"""The wiring: the service built from the two environment variables."""

from pathlib import Path

import pytest

from retrieval_service.retrieval_types import Document, SearchRequest
from retrieval_service.service_wiring import build_service
from tests.test_retrieval_service import WordCountEmbedder

SETTINGS = """
[guards]
number_guard = "rank_first"
name_guard = "off"
unit_tolerance = 0.01

[name_tagger]
labels = ["brand"]
threshold = 0.5

[units]
words = ["inch"]
"""


def test_the_service_is_built_from_the_settings_file_and_the_database_address(
    tmp_path: Path, database_url: str
) -> None:
    settings_path = tmp_path / "retrieval.toml"
    settings_path.write_text(SETTINGS)
    environment = {
        "RETRIEVAL_CONFIG": str(settings_path),
        "RETRIEVAL_DATABASE_URL": database_url,
    }

    service, store = build_service(WordCountEmbedder(), environment=environment)

    try:
        service.create_collection("c")
        service.upsert_documents(
            "c", [Document("a", "16 inch monitor"), Document("b", "15 inch monitor")]
        )
        reply = service.search("c", SearchRequest("15 inch monitor", "bm25"))
    finally:
        store.close()
    # The guard of the file ranks the 16 inch monitor lower and removes nothing.
    assert [result.id for result in reply.results] == ["b", "a"]
    assert reply.guards.ranked_lower_by_number_guard == 1
    assert not service.has_name_tagger


@pytest.mark.parametrize("missing", ["RETRIEVAL_CONFIG", "RETRIEVAL_DATABASE_URL"])
def test_an_environment_variable_that_is_not_set_is_named_in_the_error(
    missing: str,
) -> None:
    environment = {
        "RETRIEVAL_CONFIG": "retrieval.example.toml",
        "RETRIEVAL_DATABASE_URL": "postgresql://nowhere",
    }
    del environment[missing]

    with pytest.raises(ValueError, match=missing):
        build_service(WordCountEmbedder(), environment=environment)
