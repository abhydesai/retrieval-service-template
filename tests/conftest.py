"""The connection to Postgres that the tests share."""

import os
from collections.abc import Iterator

import psycopg
import pytest

# The address of the Postgres in `compose.yaml`, which `npm run check` starts.
COMPOSE_DATABASE_URL = "postgresql://retrieval:retrieval@127.0.0.1:54320/retrieval"


@pytest.fixture
def connection() -> Iterator[psycopg.Connection]:
    """A connection whose work is rolled back when the test ends."""
    url = os.environ.get("RETRIEVAL_DATABASE_URL") or COMPOSE_DATABASE_URL
    with psycopg.connect(url) as conn:
        conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
        yield conn
        conn.rollback()
