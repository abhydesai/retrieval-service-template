"""Rule 30: the package knows nothing of the example data set."""

import re
from pathlib import Path

PACKAGE = Path(__file__).parent.parent / "retrieval_service"
EXAMPLE_WORDS = ("product", "wands", "wayfair")


def words_of(text: str) -> set[str]:
    """The runs of letters in a text, in lower case, with a plural's "s" taken off.

    So `the_products` holds "product", and "production" does not.
    """
    words = set(re.findall(r"[a-z]+", text.lower()))
    return words | {word.removesuffix("s") for word in words}


def test_the_words_of_a_text_are_split_at_underscores_and_exclude_longer_words() -> None:
    assert "product" in words_of("the_Products = 1")
    assert "product" not in words_of("a production deployment")


def test_no_file_of_the_package_holds_a_word_from_the_example_data_set() -> None:
    held = [
        (path.name, word)
        for path in sorted(PACKAGE.rglob("*"))
        if path.is_file() and "__pycache__" not in path.parts
        for word in EXAMPLE_WORDS
        if word in words_of(path.read_text(encoding="utf-8"))
    ]

    assert held == []
