"""Whether a text holds every name of a query."""

from collections.abc import Sequence

from retrieval_service.split_into_words import split_into_words


def text_holds_every_name(names: Sequence[str], text: str) -> bool:
    """True when the text has each name's words together and in order."""
    text_words = split_into_words(text)
    return all(_holds_run(text_words, split_into_words(name)) for name in names)


def _holds_run(words: list[str], run: list[str]) -> bool:
    return any(
        words[start : start + len(run)] == run
        for start in range(len(words) - len(run) + 1)
    )
