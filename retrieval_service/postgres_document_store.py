"""The store in Postgres: the tables and the collections.

The store does not catch the errors of the database. A call made while Postgres cannot
be reached raises psycopg's own error, which the HTTP layer turns into one reply.
"""

import psycopg
from pgvector.psycopg import register_vector
from psycopg_pool import ConnectionPool

from retrieval_service.retrieval_types import Collection
from retrieval_service.service_errors import (
    CollectionExistsError,
    CollectionNotFoundError,
)

# The vector column has no declared length, so one table holds every collection. Rows
# of `word_counts` go with their document, and documents with their collection.
TABLES = """
CREATE TABLE IF NOT EXISTS collections (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name text NOT NULL UNIQUE,
    embedding_model text NOT NULL,
    vector_length integer NOT NULL,
    document_count bigint NOT NULL DEFAULT 0,
    word_count bigint NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS documents (
    collection_id bigint NOT NULL REFERENCES collections ON DELETE CASCADE,
    id text NOT NULL,
    text text NOT NULL,
    metadata jsonb NOT NULL,
    embedding vector NOT NULL,
    word_count integer NOT NULL,
    PRIMARY KEY (collection_id, id)
);
CREATE TABLE IF NOT EXISTS word_counts (
    collection_id bigint NOT NULL,
    word text NOT NULL,
    document_id text NOT NULL,
    count integer NOT NULL,
    PRIMARY KEY (collection_id, word, document_id),
    FOREIGN KEY (collection_id, document_id) REFERENCES documents ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS word_counts_of_a_document
    ON word_counts (collection_id, document_id);
"""

# The number of the advisory lock taken while the tables are created. Any number that
# the processes of the service share.
SETUP_LOCK = 7_301_905

COLLECTION_COLUMNS = "name, embedding_model, vector_length, document_count"


def _register_vector_type(connection: psycopg.Connection) -> None:
    """Teach a new connection of the pool the vector type."""
    register_vector(connection)
    # The lookup of the type opened a transaction, and the pool wants none left open.
    connection.commit()


def open_document_store(database_url: str) -> "PostgresDocumentStore":
    """Connect to Postgres, and create the extension and the tables if missing."""
    with psycopg.connect(database_url) as connection:
        # Two processes that start together on an empty database would both find the
        # tables missing and one would fail. The lock, held until the commit, makes
        # the second wait and then find them.
        connection.execute("SELECT pg_advisory_xact_lock(%s)", (SETUP_LOCK,))
        connection.execute("CREATE EXTENSION IF NOT EXISTS vector")
        connection.execute(TABLES)
    pool = ConnectionPool(database_url, configure=_register_vector_type, open=True)
    return PostgresDocumentStore(pool)


class PostgresDocumentStore:
    """The `DocumentStore` over Postgres with pgvector.

    Each method runs in one transaction, which `pool.connection()` commits when its
    block ends and rolls back when the block raises.
    """

    def __init__(self, pool: ConnectionPool) -> None:
        self._pool = pool

    def close(self) -> None:
        """Close the connections to Postgres."""
        self._pool.close()

    def create_collection(
        self, name: str, embedding_model: str, vector_length: int
    ) -> Collection:
        """Create an empty collection."""
        with self._pool.connection() as connection:
            created = connection.execute(
                "INSERT INTO collections (name, embedding_model, vector_length)"
                " VALUES (%s, %s, %s) ON CONFLICT (name) DO NOTHING RETURNING id",
                (name, embedding_model, vector_length),
            ).fetchone()
        if created is None:
            raise CollectionExistsError(name)
        return Collection(name, embedding_model, vector_length, document_count=0)

    def list_collections(self) -> list[Collection]:
        """Every collection, ordered by name."""
        with self._pool.connection() as connection:
            rows = connection.execute(
                f"SELECT {COLLECTION_COLUMNS} FROM collections ORDER BY name"
            ).fetchall()
        return [Collection(*row) for row in rows]

    def read_collection(self, name: str) -> Collection:
        """One collection by its name."""
        with self._pool.connection() as connection:
            row = connection.execute(
                f"SELECT {COLLECTION_COLUMNS} FROM collections WHERE name = %s", (name,)
            ).fetchone()
        if row is None:
            raise CollectionNotFoundError(name)
        return Collection(*row)

    def delete_collection(self, name: str) -> None:
        """Delete a collection with its documents and word counts."""
        with self._pool.connection() as connection:
            deleted = connection.execute(
                "DELETE FROM collections WHERE name = %s", (name,)
            ).rowcount
        if not deleted:
            raise CollectionNotFoundError(name)
