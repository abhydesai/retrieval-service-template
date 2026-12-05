"""The connection to Postgres that the tests share."""

from collections.abc import Iterator

import psycopg
import pytest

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
