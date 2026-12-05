"""Split a text into the words that BM25 and the name guard compare."""

import re

# A decimal number first, so that "72.5" stays one word; then a run of letters and digits.
WORD = re.compile(r"\d+\.\d+|[^\W_]+")


def split_into_words(text: str) -> list[str]:
    """The lower-cased runs of letters and digits in a text, in order."""
    return WORD.findall(text.lower())
