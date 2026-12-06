"""The function that builds the service from the settings file and the environment."""

import os
from collections.abc import Mapping
from pathlib import Path

from retrieval_service.postgres_document_store import (
    PostgresDocumentStore,
    open_document_store,
)
from retrieval_service.retrieval_service import RetrievalService
from retrieval_service.service_settings import read_settings
from retrieval_service.swap_points import Embedder, NameTagger

SETTINGS_PATH_VARIABLE = "RETRIEVAL_CONFIG"
DATABASE_URL_VARIABLE = "RETRIEVAL_DATABASE_URL"


def build_service(
    embedder: Embedder,
    name_tagger: NameTagger | None = None,
    environment: Mapping[str, str] = os.environ,
) -> tuple[RetrievalService, PostgresDocumentStore]:
    """The service over a store in Postgres, and the store, which the caller closes.

    The settings file is named by RETRIEVAL_CONFIG and the database's address is read
    from RETRIEVAL_DATABASE_URL. Both are read before Postgres is reached.
    """
    settings = read_settings(Path(_read_variable(environment, SETTINGS_PATH_VARIABLE)))
    database_url = _read_variable(environment, DATABASE_URL_VARIABLE)
    store = open_document_store(database_url)
    return RetrievalService(store, embedder, settings.guards, name_tagger), store


def _read_variable(environment: Mapping[str, str], name: str) -> str:
    value = environment.get(name)
    if not value:
        raise ValueError(f"the environment variable {name} is not set")
    return value
