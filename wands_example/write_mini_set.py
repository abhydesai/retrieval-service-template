"""Write the mini set of `data/wands-mini/` from the full WANDS data set.

Run with `uv run python -m wands_example.write_mini_set` after the download. The mini
set is the first 30 queries, and for each query at most 15 products of each label.
"""

import csv
from collections import Counter
from pathlib import Path

from wands_example.download import FULL_SET_FOLDER
from wands_example.read_wands import MINI_SET_FOLDER

QUERIES = 30
PRODUCTS_OF_EACH_LABEL = 15

Rows = list[dict[str, str]]


def select_mini_set(
    queries: Rows, labels: Rows, products: Rows
) -> tuple[Rows, Rows, Rows]:
    """The rows of the mini set, each file's in the order of the full set."""
    kept_queries = queries[:QUERIES]
    query_ids = {row["query_id"] for row in kept_queries}
    seen: Counter[tuple[str, str]] = Counter()
    kept_labels = []
    for row in labels:
        of_query_and_label = (row["query_id"], row["label"])
        if (
            row["query_id"] in query_ids
            and seen[of_query_and_label] < PRODUCTS_OF_EACH_LABEL
        ):
            seen[of_query_and_label] += 1
            kept_labels.append(row)
    product_ids = {row["product_id"] for row in kept_labels}
    kept_products = [row for row in products if row["product_id"] in product_ids]
    return kept_queries, kept_labels, kept_products


def write_mini_set(full: Path = FULL_SET_FOLDER, mini: Path = MINI_SET_FOLDER) -> None:
    """Read the three files of the full set and write those of the mini set."""
    names = ("query.csv", "label.csv", "product.csv")
    full_rows = [_read(full / name) for name in names]
    mini.mkdir(parents=True, exist_ok=True)
    for name, rows in zip(names, select_mini_set(*full_rows)):
        with (mini / name).open("w", encoding="utf-8", newline="") as file:
            writer = csv.DictWriter(
                file, rows[0].keys(), delimiter="\t", lineterminator="\n"
            )
            writer.writeheader()
            writer.writerows(rows)
        print(f"{mini / name}: {len(rows):,} rows")


def _read(path: Path) -> Rows:
    with path.open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file, delimiter="\t"))


if __name__ == "__main__":
    write_mini_set()
