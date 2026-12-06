"""Rule 30: the package knows nothing of the example data set."""

from pathlib import Path

PACKAGE = Path(__file__).parent.parent / "retrieval_service"
EXAMPLE_WORDS = ("product", "wands", "wayfair")


def test_no_file_of_the_package_holds_a_word_from_the_example_data_set() -> None:
    held = [
        (path.name, word)
        for path in sorted(PACKAGE.rglob("*"))
        if path.is_file() and "__pycache__" not in path.parts
        for word in EXAMPLE_WORDS
        if word in path.read_text(encoding="utf-8").lower()
    ]

    assert held == []
