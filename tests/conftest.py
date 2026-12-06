"""The connection to Postgres that the tests share."""

from collections.abc import Iterator

import psycopg
import pytest

from retrieval_service.postgres_document_store import (
    PostgresDocumentStore,
    open_document_store,
)

# The address of the Postgres in `compose.yaml`, which `npm run check` starts. The tests
# use no other database: RETRIEVAL_DATABASE_URL may name one that holds real documents.
COMPOSE_DATABASE_URL = "postgresql://retrieval:retrieval@127.0.0.1:54320/retrieval"


@pytest.fixture
def connection() -> Iterator[psycopg.Connection]:
    """A connection whose work is rolled back when the test ends."""
    with psycopg.connect(COMPOSE_DATABASE_URL) as conn:
        conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
        yield conn
        conn.rollback()


@pytest.fixture
def database_url() -> Iterator[str]:
    """An address whose tables are in a schema of their own, dropped after the test."""
    # The store commits its writes. In a schema of its own, a test neither sees nor
    # removes the documents the example loaded into this database.
    with psycopg.connect(COMPOSE_DATABASE_URL, autocommit=True) as conn:
        conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
        conn.execute("DROP SCHEMA IF EXISTS store_tests CASCADE")
        conn.execute("CREATE SCHEMA store_tests")
    yield COMPOSE_DATABASE_URL + "?options=-csearch_path%3Dstore_tests,public"
    with psycopg.connect(COMPOSE_DATABASE_URL, autocommit=True) as conn:
        conn.execute("DROP SCHEMA store_tests CASCADE")


@pytest.fixture
def store(database_url: str) -> Iterator[PostgresDocumentStore]:
    """A store over the schema of the tests."""
    document_store = open_document_store(database_url)
    yield document_store
    document_store.close()
