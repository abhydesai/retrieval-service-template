"""The errors the service raises."""


class CollectionNotFoundError(Exception):
    """The collection does not exist."""


class CollectionExistsError(Exception):
    """A collection with that name exists."""


class InvalidRequestError(Exception):
    """A request the service does not take; the message says what is wrong with it."""


class EmbedderMismatchError(Exception):
    """The collection was made with another embedding model or vector length."""
