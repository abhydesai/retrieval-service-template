"""Rules 36 and 37: the reader of the example, over made-up rows and files."""

from pathlib import Path

from wands_example.read_wands import (
    document_of,
    read_documents,
    read_grades,
    read_queries,
)


def row_of(features: str, description: str = "a lamp for a desk") -> dict[str, str]:
    """A made-up row of the products' file."""
    return {
        "product_id": "7",
        "product_name": "desk lamp",
        "product_class": "Lamps",
        "category hierarchy": "Lighting / Lamps",
        "product_description": description,
        "product_features": features,
    }


def test_a_repeated_attribute_key_keeps_its_values_as_a_list() -> None:
    document = document_of(row_of("colour:brass|height : 15|colour:black"))

    assert document.metadata == {"colour": ["brass", "black"], "height": "15"}


def test_a_pair_with_an_empty_key_or_an_empty_value_is_dropped() -> None:
    document = document_of(row_of("colour:brass|:15|height:|no colon||"))

    assert document.metadata == {"colour": "brass"}
    assert document.text.endswith("colour: brass")


def test_a_value_keeps_a_colon_after_the_first() -> None:
    document = document_of(row_of("ratio:16:9"))

    assert document.metadata == {"ratio": "16:9"}


def test_the_attributes_are_appended_after_the_description() -> None:
    document = document_of(row_of("colour:brass|height:15"))

    assert document.id == "7"
    assert document.text == (
        "desk lamp\nLamps\nLighting / Lamps\na lamp for a desk\ncolour: brass\nheight: 15"
    )


def test_a_part_that_is_empty_leaves_no_empty_line_in_the_text() -> None:
    document = document_of(row_of("", description=""))

    assert document.text == "desk lamp\nLamps\nLighting / Lamps"
    assert document.metadata == {}


def test_the_three_files_are_read_as_documents_queries_and_grades(tmp_path: Path) -> None:
    (tmp_path / "product.csv").write_text(
        "product_id\tproduct_name\tproduct_class\tcategory hierarchy\t"
        "product_description\tproduct_features\trating_count\n"
        # A missing class and description, and an inch mark in the name.
        '7\t15" desk lamp\t\tLighting\t\tcolour:brass\t2.0\n',
        encoding="utf-8",
    )
    (tmp_path / "query.csv").write_text(
        "query_id\tquery\tquery_class\n3\tdesk lamp\tLamps\n", encoding="utf-8"
    )
    (tmp_path / "label.csv").write_text(
        "id\tquery_id\tproduct_id\tlabel\n"
        "0\t3\t7\tExact\n1\t3\t8\tPartial\n2\t3\t9\tIrrelevant\n3\t3\t9\tPartial\n",
        encoding="utf-8",
    )

    (document,) = read_documents(tmp_path)

    assert document.text == '15" desk lamp\nLighting\ncolour: brass'
    assert read_queries(tmp_path) == {"3": "desk lamp"}
    # Document 9 is labelled twice, and the later label is kept.
    assert read_grades(tmp_path) == {"3": {"7": 2, "8": 1, "9": 1}}
