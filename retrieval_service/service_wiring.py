"""The functions that build the service from the settings file and the environment."""

import os
from collections.abc import Mapping
from pathlib import Path

from retrieval_service.postgres_document_store import (
    PostgresDocumentStore,
    open_document_store,
)
from retrieval_service.retrieval_service import RetrievalService
from retrieval_service.service_settings import ServiceSettings, read_settings
from retrieval_service.swap_points import Embedder, NameTagger

SETTINGS_PATH_VARIABLE = "RETRIEVAL_CONFIG"
DATABASE_URL_VARIABLE = "RETRIEVAL_DATABASE_URL"


def read_environment(
    environment: Mapping[str, str] = os.environ,
) -> tuple[ServiceSettings, str]:
    """The settings of the file RETRIEVAL_CONFIG names, and RETRIEVAL_DATABASE_URL."""
    settings = read_settings(Path(_read_variable(environment, SETTINGS_PATH_VARIABLE)))
    return settings, _read_variable(environment, DATABASE_URL_VARIABLE)


def build_service(
    settings: ServiceSettings,
    database_url: str,
    embedder: Embedder,
    name_tagger: NameTagger | None = None,
) -> tuple[RetrievalService, PostgresDocumentStore]:
    """The service over a store in Postgres, and the store, which the caller closes.

    The caller makes the embedder and the name tagger, the tagger from
    `settings.name_tagger`. Only the guards' settings are used here.
    """
    store = open_document_store(database_url)
    return RetrievalService(store, embedder, settings.guards, name_tagger), store


def _read_variable(environment: Mapping[str, str], name: str) -> str:
    # A variable set to nothing, as in a copy of `.env.example`, is not set.
    value = environment.get(name)
    if not value:
        raise ValueError(f"the environment variable {name} is not set")
    return value
