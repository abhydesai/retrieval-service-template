"""The errors the service raises."""


class CollectionNotFoundError(Exception):
    """The collection does not exist."""


class CollectionExistsError(Exception):
    """A collection with that name exists."""
