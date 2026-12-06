"""The reader of WANDS: its products as documents, its queries and its graded labels.

It reads a folder that holds `product.csv`, `query.csv` and `label.csv` as the data set
publishes them: tab-separated, with a header row. The full set and the mini set in
`data/wands-mini/` have the same form.
"""

import csv
from collections.abc import Iterator
from pathlib import Path

from retrieval_service.retrieval_types import Document, MetadataValue

MINI_SET_FOLDER = Path(__file__).parent.parent / "data" / "wands-mini"
GRADES = {"Exact": 2, "Partial": 1, "Irrelevant": 0}


def read_documents(folder: Path) -> list[Document]:
    """One document per product, in the order of the file."""
    return [document_of(row) for row in _read_rows(folder / "product.csv")]


def read_queries(folder: Path) -> dict[str, str]:
    """The text of each query, by its id, in the order of the file."""
    return {row["query_id"]: row["query"] for row in _read_rows(folder / "query.csv")}


def read_grades(folder: Path) -> dict[str, dict[str, int]]:
    """For each query's id, the grade of each labelled document, by the document's id.

    The data set labels some pairs of a query and a product twice, a few of them with
    two different labels. The later label in the file is kept.
    """
    grades: dict[str, dict[str, int]] = {}
    for row in _read_rows(folder / "label.csv"):
        grades.setdefault(row["query_id"], {})[row["product_id"]] = GRADES[row["label"]]
    return grades


def document_of(row: dict[str, str]) -> Document:
    """A product as a document: its text, and its attributes as metadata."""
    attributes = read_attributes(row["product_features"])
    parts = [
        row["product_name"],
        row["product_class"],
        row["category hierarchy"],
        row["product_description"],
        # Last, so that an embedding model that cuts a long text still reads the
        # name and the description.
        *(f"{key}: {value}" for key, value in attributes),
    ]
    text = "\n".join(part for part in parts if part)
    return Document(row["product_id"], text, metadata_of(attributes))


def read_attributes(features: str) -> list[tuple[str, str]]:
    """The pairs of a product's `key:value|key:value` text, in its order.

    A pair with an empty key or an empty value is dropped, and so is a piece with no
    colon. A value keeps any further colon.
    """
    pairs = (piece.partition(":") for piece in features.split("|"))
    stripped = ((key.strip(), value.strip()) for key, _, value in pairs)
    return [(key, value) for key, value in stripped if key and value]


def metadata_of(attributes: list[tuple[str, str]]) -> dict[str, MetadataValue]:
    """One key per attribute. A key that appears more than once holds a list."""
    metadata: dict[str, MetadataValue] = {}
    for key, value in attributes:
        held = metadata.get(key)
        if held is None:
            metadata[key] = value
        elif isinstance(held, list):
            metadata[key] = [*held, value]
        else:
            metadata[key] = [held, value]
    return metadata


def _read_rows(path: Path) -> Iterator[dict[str, str]]:
    # Read as pandas reads the file in the data set's own examples: a tab separates,
    # and a field in double quotes can hold one. A cell that is missing is "".
    with path.open(encoding="utf-8", newline="") as file:
        for row in csv.DictReader(file, delimiter="\t"):
            yield {key: value or "" for key, value in row.items()}
