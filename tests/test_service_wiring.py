"""The wiring: the service built from the two environment variables."""

from pathlib import Path

import pytest

from retrieval_service.retrieval_types import Document, SearchRequest
from retrieval_service.service_wiring import build_service, read_environment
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
words = ["inch", "cm"]
"""


@pytest.fixture
def settings_path(tmp_path: Path) -> str:
    path = tmp_path / "retrieval.toml"
    path.write_text(SETTINGS)
    return str(path)


def test_the_service_is_built_from_the_settings_file_and_the_database_address(
    settings_path: str, database_url: str
) -> None:
    environment = {
        "RETRIEVAL_CONFIG": settings_path,
        "RETRIEVAL_DATABASE_URL": database_url,
    }

    settings, address = read_environment(environment)
    service, store = build_service(settings, address, WordCountEmbedder())

    try:
        service.create_collection("c")
        service.upsert_documents(
            "c", [Document("a", "15 cm monitor"), Document("b", "38.1 cm monitor")]
        )
        reply = service.search("c", SearchRequest("15 inch monitor", "bm25"))
    finally:
        store.close()
    # With the file's unit words, 38.1 cm is 15 inches and 15 cm is not, and the file's
    # guard ranks the 15 cm monitor lower. Read as bare numbers, "a" would pass.
    assert [result.id for result in reply.results] == ["b", "a"]
    assert reply.guards.ranked_lower_by_number_guard == 1
    assert not service.has_name_tagger


@pytest.mark.parametrize("missing", ["RETRIEVAL_CONFIG", "RETRIEVAL_DATABASE_URL"])
@pytest.mark.parametrize("left", ["out", "empty"])
def test_an_environment_variable_that_is_not_set_or_is_empty_is_named_in_the_error(
    settings_path: str, missing: str, left: str
) -> None:
    environment = {
        "RETRIEVAL_CONFIG": settings_path,
        "RETRIEVAL_DATABASE_URL": "postgresql://nowhere",
    }
    if left == "out":
        del environment[missing]
    else:
        environment[missing] = ""

    with pytest.raises(ValueError, match=missing):
        read_environment(environment)
