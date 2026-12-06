"""The choice of the mini set's rows, over made-up rows."""

from wands_example.write_mini_set import select_mini_set


def test_the_mini_set_is_the_first_queries_with_a_cap_on_each_label() -> None:
    queries = [{"query_id": str(number)} for number in range(31)]
    labels = [
        {"query_id": query, "product_id": f"{query}-{label}-{number}", "label": label}
        for query in ("0", "30")
        for label in ("Exact", "Partial")
        for number in range(16)
    ]
    products = [{"product_id": row["product_id"]} for row in reversed(labels)]
    products.append({"product_id": "labelled for no query"})

    kept_queries, kept_labels, kept_products = select_mini_set(queries, labels, products)

    assert [row["query_id"] for row in kept_queries] == [str(n) for n in range(30)]
    # Query 30 is the thirty-first, and the sixteenth product of a label is past the cap.
    assert kept_labels == [
        row
        for row in labels
        if row["query_id"] == "0" and not row["product_id"].endswith("-15")
    ]
    assert len(kept_products) == 30
    assert {row["product_id"] for row in kept_products} == {
        row["product_id"] for row in kept_labels
    }
