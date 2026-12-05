"""The pgvector facts that one shared table for all collections rests on."""

import psycopg
import pytest


@pytest.fixture
def table_of_two_lengths(connection: psycopg.Connection) -> psycopg.Connection:
    """A table whose vector column has no declared length, holding two lengths."""
    connection.execute(
        "CREATE TEMPORARY TABLE documents (id text PRIMARY KEY, embedding vector)"
    )
    connection.execute(
        "INSERT INTO documents VALUES"
        " ('near', '[1, 0, 0]'), ('far', '[0, 1, 0]'), ('short', '[1, 0]')"
    )
    return connection


def test_a_vector_column_with_no_declared_length_holds_vectors_of_two_lengths(
    table_of_two_lengths: psycopg.Connection,
) -> None:
    rows = table_of_two_lengths.execute(
        "SELECT id, vector_dims(embedding) FROM documents ORDER BY id"
    ).fetchall()

    assert rows == [("far", 3), ("near", 3), ("short", 2)]


def test_a_distance_between_vectors_of_two_lengths_is_an_error(
    table_of_two_lengths: psycopg.Connection,
) -> None:
    with pytest.raises(psycopg.errors.DataException, match="different vector dimensions"):
        table_of_two_lengths.execute(
            "SELECT embedding <=> '[1, 0, 0]' FROM documents"
        ).fetchall()


def test_a_search_over_the_rows_of_one_length_orders_them_by_cosine_distance(
    table_of_two_lengths: psycopg.Connection,
) -> None:
    rows = table_of_two_lengths.execute(
        "SELECT id FROM documents WHERE vector_dims(embedding) = 3"
        " ORDER BY embedding <=> '[1, 0, 0]', id"
    ).fetchall()

    assert rows == [("near",), ("far",)]
