"""The store in Postgres: the tables, the writes and the reads the searches need.

The store does not catch the errors of the database. A call made while Postgres cannot
be reached raises psycopg's own error, which the HTTP layer turns into one reply.
"""

from collections.abc import Mapping, Sequence
from typing import LiteralString

import psycopg
from pgvector import Vector
from pgvector.psycopg import register_vector
from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool

from retrieval_service.filter_conditions import filter_conditions
from retrieval_service.retrieval_types import (
    RESULTS_PER_SEARCH,
    Collection,
    Document,
    DocumentToStore,
    MetadataScalar,
)
from retrieval_service.score_bm25 import CollectionWordCounts, DocumentWordCounts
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
# The condition of a delete by ids, which takes the list of ids as its parameter.
WITH_AN_ID: list[LiteralString] = ["id = ANY(%s)"]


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

    def upsert_documents(
        self, collection_name: str, documents: Sequence[DocumentToStore]
    ) -> int:
        """Write documents, replacing the ones whose id exists. All or none."""
        # When one request holds an id twice, the last one is kept, as it would be if
        # the two had been sent one after the other.
        by_id = {entry.document.id: entry for entry in documents}
        with self._pool.connection() as connection:
            collection_id, vector_length = _lock_collection(connection, collection_name)
            # Every document of the request is checked, also one that a later document
            # with its id replaces, and before the first row is written.
            for entry in documents:
                if len(entry.embedding) != vector_length:
                    raise ValueError(
                        f"document {entry.document.id!r} has a vector of length"
                        f" {len(entry.embedding)}, and the collection holds"
                        f" {vector_length}"
                    )
            # A replaced document is deleted and written again, so its old word counts
            # go with it and the totals change by the difference.
            entries = list(by_id.values())
            removed, removed_words = _delete_rows(
                connection, collection_id, WITH_AN_ID, [list(by_id)]
            )
            _insert_rows(connection, collection_id, entries)
            written_words = sum(sum(entry.word_counts.values()) for entry in entries)
            _change_totals(
                connection,
                collection_id,
                documents=len(by_id) - removed,
                words=written_words - removed_words,
            )
        return len(by_id)

    def delete_documents(self, collection_name: str, ids: Sequence[str]) -> int:
        """Delete documents by id, and return how many existed."""
        with self._pool.connection() as connection:
            collection_id, _ = _lock_collection(connection, collection_name)
            removed, removed_words = _delete_rows(
                connection, collection_id, WITH_AN_ID, [list(ids)]
            )
            _change_totals(
                connection, collection_id, documents=-removed, words=-removed_words
            )
        return removed

    def delete_documents_by_filter(
        self, collection_name: str, filter: Mapping[str, MetadataScalar]
    ) -> int:
        """Delete the documents that pass a filter, and return how many there were."""
        # An empty filter has no condition, so it deletes every document of the
        # collection. The service refuses one before it reaches the store.
        conditions, parameters = filter_conditions(filter)
        with self._pool.connection() as connection:
            collection_id, _ = _lock_collection(connection, collection_name)
            removed, removed_words = _delete_rows(
                connection, collection_id, conditions, parameters
            )
            _change_totals(
                connection, collection_id, documents=-removed, words=-removed_words
            )
        return removed

    def nearest_documents(
        self,
        collection_name: str,
        vector: Sequence[float],
        filter: Mapping[str, MetadataScalar],
    ) -> list[tuple[str, float]]:
        """The ids of the 100 documents nearest by cosine, each with 1 - distance."""
        conditions, parameters = filter_conditions(filter)
        where = " AND ".join(["collection_id = %s", *conditions])
        query_vector = Vector(list(vector))
        with self._pool.connection() as connection:
            collection_id = _collection_id(connection, collection_name)
            # No index is used, so every vector is compared and the order is exact.
            # Every row of a collection has its length, which the upsert checks.
            return connection.execute(
                f"SELECT id, 1 - (embedding <=> %s) FROM documents WHERE {where}"
                " ORDER BY embedding <=> %s, id LIMIT %s",
                (
                    query_vector,
                    collection_id,
                    *parameters,
                    query_vector,
                    RESULTS_PER_SEARCH,
                ),
            ).fetchall()

    def read_word_counts(
        self,
        collection_name: str,
        query_words: Sequence[str],
        filter: Mapping[str, MetadataScalar],
    ) -> tuple[list[DocumentWordCounts], CollectionWordCounts]:
        """The counts BM25 needs, of the documents that pass the filter."""
        words = list(set(query_words))
        conditions, parameters = filter_conditions(filter)
        where = " AND ".join(["w.collection_id = %s", "w.word = ANY(%s)", *conditions])
        with self._pool.connection() as connection:
            # The three reads must see one state of the collection, so that a write
            # between them cannot give counts that disagree with the totals.
            connection.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
            totals = connection.execute(
                "SELECT id, document_count, word_count FROM collections WHERE name = %s",
                (collection_name,),
            ).fetchone()
            if totals is None:
                raise CollectionNotFoundError(collection_name)
            collection_id, document_count, word_count = totals
            rows = connection.execute(
                "SELECT w.document_id, d.word_count, w.word, w.count FROM word_counts w"
                " JOIN documents d"
                " ON d.collection_id = w.collection_id AND d.id = w.document_id"
                f" WHERE {where}",
                (collection_id, words, *parameters),
            ).fetchall()
            # Counted over the whole collection, whatever the filter, as BM25 defines
            # it. Counted at each search, so a deleted document leaves no trace.
            holding = connection.execute(
                "SELECT word, count(*) FROM word_counts"
                " WHERE collection_id = %s AND word = ANY(%s) GROUP BY word",
                (collection_id, words),
            ).fetchall()
        lengths: dict[str, int] = {}
        counts: dict[str, dict[str, int]] = {}
        for document_id, length, word, count in rows:
            lengths[document_id] = length
            counts.setdefault(document_id, {})[word] = count
        documents = [
            DocumentWordCounts(document_id, lengths[document_id], counts[document_id])
            for document_id in lengths
        ]
        return documents, CollectionWordCounts(document_count, word_count, dict(holding))

    def read_documents(
        self, collection_name: str, ids: Sequence[str]
    ) -> dict[str, Document]:
        """The documents with the given ids that exist, by id."""
        with self._pool.connection() as connection:
            collection_id = _collection_id(connection, collection_name)
            rows = connection.execute(
                "SELECT id, text, metadata FROM documents"
                " WHERE collection_id = %s AND id = ANY(%s)",
                (collection_id, list(ids)),
            ).fetchall()
        return {row[0]: Document(*row) for row in rows}


def _collection_id(connection: psycopg.Connection, name: str) -> int:
    row = connection.execute(
        "SELECT id FROM collections WHERE name = %s", (name,)
    ).fetchone()
    if row is None:
        raise CollectionNotFoundError(name)
    return row[0]


def _lock_collection(connection: psycopg.Connection, name: str) -> tuple[int, int]:
    """The id and vector length of a collection, whose row is locked for the write."""
    # The lock makes two writes to one collection run one after the other, so each
    # changes the totals from the values the other left.
    row = connection.execute(
        "SELECT id, vector_length FROM collections WHERE name = %s FOR UPDATE", (name,)
    ).fetchone()
    if row is None:
        raise CollectionNotFoundError(name)
    return row


def _delete_rows(
    connection: psycopg.Connection,
    collection_id: int,
    conditions: Sequence[LiteralString],
    parameters: Sequence[object],
) -> tuple[int, int]:
    """Delete the documents of a collection that meet every condition.

    Returns how many there were and how many words they held.
    """
    where = " AND ".join(["collection_id = %s", *conditions])
    rows = connection.execute(
        f"DELETE FROM documents WHERE {where} RETURNING word_count",
        (collection_id, *parameters),
    ).fetchall()
    return len(rows), sum(row[0] for row in rows)


def _insert_rows(
    connection: psycopg.Connection,
    collection_id: int,
    documents: Sequence[DocumentToStore],
) -> None:
    with connection.cursor() as cursor:
        cursor.executemany(
            "INSERT INTO documents"
            " (collection_id, id, text, metadata, embedding, word_count)"
            " VALUES (%s, %s, %s, %s, %s, %s)",
            [
                (
                    collection_id,
                    entry.document.id,
                    entry.document.text,
                    Jsonb(dict(entry.document.metadata)),
                    Vector(list(entry.embedding)),
                    sum(entry.word_counts.values()),
                )
                for entry in documents
            ],
        )
        cursor.executemany(
            "INSERT INTO word_counts (collection_id, word, document_id, count)"
            " VALUES (%s, %s, %s, %s)",
            [
                (collection_id, word, entry.document.id, count)
                for entry in documents
                for word, count in entry.word_counts.items()
            ],
        )


def _change_totals(
    connection: psycopg.Connection, collection_id: int, documents: int, words: int
) -> None:
    connection.execute(
        "UPDATE collections SET document_count = document_count + %s,"
        " word_count = word_count + %s WHERE id = %s",
        (documents, words, collection_id),
    )
