"""The errors the service raises, each with the code and status of its HTTP reply."""

from typing import ClassVar

# What the HTTP layer answers when Postgres cannot be reached. The store raises
# psycopg's own error for that, so it has no class here.
STORE_UNAVAILABLE_CODE = "store_unavailable"
STORE_UNAVAILABLE_STATUS = 503


class ServiceError(Exception):
    """An error of the service. Its text is the message of the reply."""

    code: ClassVar[str]
    status: ClassVar[int]


class CollectionNotFoundError(ServiceError):
    """The collection does not exist. Raised with the collection's name."""

    code = "collection_not_found"
    status = 404

    def __str__(self) -> str:
        # A store someone else wrote may raise this without the name.
        if not self.args:
            return "the collection does not exist"
        return f"the collection {self.args[0]!r} does not exist"


class CollectionExistsError(ServiceError):
    """A collection with that name exists. Raised with the collection's name."""

    code = "collection_exists"
    status = 409

    def __str__(self) -> str:
        if not self.args:
            return "a collection with that name exists"
        return f"a collection named {self.args[0]!r} exists"


class InvalidRequestError(ServiceError):
    """A request the service does not take; the message says what is wrong with it."""

    code = "invalid_request"
    status = 422


class EmbedderMismatchError(ServiceError):
    """The collection was made with another embedding model or vector length."""

    code = "embedder_mismatch"
    status = 409
