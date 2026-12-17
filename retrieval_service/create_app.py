"""The HTTP layer: the endpoints over the service, and every error in one shape."""

import logging
from collections.abc import AsyncGenerator, Callable
from contextlib import asynccontextmanager
from dataclasses import asdict
from typing import Any

import psycopg
from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, field_validator

from retrieval_service.retrieval_service import RetrievalService
from retrieval_service.retrieval_types import (
    Document,
    GuardSetting,
    MetadataScalar,
    MetadataValue,
    SearchMode,
    SearchRequest,
    SearchResult,
)
from retrieval_service.service_errors import (
    STORE_UNAVAILABLE_CODE,
    STORE_UNAVAILABLE_STATUS,
    InvalidRequestError,
    ServiceError,
)

logger = logging.getLogger(__name__)


class _Body(BaseModel):
    """A request's body. A value of another kind is refused and not converted, so the
    text "5" is not a k of 5, and a key the endpoint does not have is refused."""

    model_config = ConfigDict(strict=True, extra="forbid")


class CollectionToCreate(_Body):
    name: str


class DocumentToUpsert(_Body):
    id: str
    text: str
    metadata: dict[str, MetadataValue] = {}


class DocumentsToUpsert(_Body):
    documents: list[DocumentToUpsert]


class DocumentsToDelete(_Body):
    ids: list[str] | None = None
    filter: dict[str, MetadataScalar] | None = None

    @field_validator("ids", "filter")
    @classmethod
    def _a_key_sent_is_not_null(cls, value: Any) -> Any:
        # Runs on a value that was sent, so `None` below means a key left out.
        if value is None:
            raise ValueError("leave the key out, a delete gives ids or a filter")
        return value


class SearchToRun(_Body):
    query: str
    mode: SearchMode
    k: int = 10
    filter: dict[str, MetadataScalar] = {}
    include_metadata: bool = False
    number_guard: GuardSetting | None = None
    name_guard: GuardSetting | None = None

    @field_validator("number_guard", "name_guard")
    @classmethod
    def _a_guard_sent_is_not_null(cls, guard: GuardSetting | None) -> GuardSetting:
        # Runs on a value that was sent, not on the default of a guard left out.
        if guard is None:
            raise ValueError("leave the guard out to follow the settings")
        return guard


def create_app(
    service: RetrievalService, at_shutdown: Callable[[], None] | None = None
) -> FastAPI:
    """The app whose endpoints call one service.

    `at_shutdown` is called when the server stops, after its last request.
    """
    # The bodies above check only the kind of each value. The limits, the empty texts
    # and a collection's name are checked by the service, which raises
    # `InvalidRequestError`, so a caller of the library is refused the same requests.

    @asynccontextmanager
    async def call_at_shutdown(app: FastAPI) -> AsyncGenerator[None]:
        yield
        if at_shutdown is not None:
            at_shutdown()

    app = FastAPI(title="Retrieval service", lifespan=call_at_shutdown)
    _reply_to_errors(app)

    @app.get("/healthz")
    def healthz() -> dict[str, Any]:
        # Says that the process answers. It does not reach Postgres.
        return {"status": "ok", "name_tagger": service.has_name_tagger}

    @app.get("/collections")
    def list_collections() -> dict[str, Any]:
        return {"collections": [asdict(one) for one in service.list_collections()]}

    @app.post("/collections", status_code=201)
    def create_collection(body: CollectionToCreate) -> dict[str, Any]:
        return asdict(service.create_collection(body.name))

    @app.delete("/collections/{name}", status_code=204)
    def delete_collection(name: str) -> Response:
        service.delete_collection(name)
        return Response(status_code=204)

    @app.post("/collections/{name}/documents")
    def upsert_documents(name: str, body: DocumentsToUpsert) -> dict[str, int]:
        documents = [Document(d.id, d.text, d.metadata) for d in body.documents]
        return {"upserted": service.upsert_documents(name, documents)}

    @app.post("/collections/{name}/documents/delete")
    def delete_documents(name: str, body: DocumentsToDelete) -> dict[str, int]:
        # Which of the two keys a body gives is a matter of the body, so it is checked
        # here. The service has one method for each.
        if body.ids is not None and body.filter is None:
            return {"deleted": service.delete_documents(name, body.ids)}
        if body.filter is not None and body.ids is None:
            return {"deleted": service.delete_documents_by_filter(name, body.filter)}
        raise InvalidRequestError("a delete gives either ids or a filter, and not both")

    @app.post("/collections/{name}/search")
    def search(name: str, body: SearchToRun) -> dict[str, Any]:
        reply = service.search(name, SearchRequest(**body.model_dump()))
        return {
            "results": [_result_as_json(result) for result in reply.results],
            "guards": asdict(reply.guards),
        }

    return app


def _result_as_json(result: SearchResult) -> dict[str, Any]:
    """A result with the key `metadata` only when the request asked for it."""
    as_json: dict[str, Any] = {
        "id": result.id,
        "score": result.score,
        "text": result.text,
    }
    if result.metadata is not None:
        # A store may give a mapping that is not a dict.
        as_json["metadata"] = dict(result.metadata)
    return as_json


def _error_reply(status: int, code: str, message: str) -> JSONResponse:
    return JSONResponse({"error": {"code": code, "message": message}}, status)


def _reply_to_errors(app: FastAPI) -> None:
    """Give the errors of the spec's table their one shape.

    Only those five. A path or a method the app does not have, and an error nothing
    here names, get the framework's own reply: 404, 405 or 500 in its shape. One such
    500 is a document that passes the service's checks and that Postgres refuses, such
    as a text with a zero byte.
    """

    @app.exception_handler(ServiceError)
    def reply_to_service_error(request: Request, error: ServiceError) -> JSONResponse:
        return _error_reply(error.status, error.code, str(error))

    @app.exception_handler(RequestValidationError)
    def reply_to_a_body_that_does_not_fit(
        request: Request, error: RequestValidationError
    ) -> JSONResponse:
        # Where each value is wrong and why, without the value that was sent.
        message = "; ".join(
            f"{'.'.join(str(part) for part in one['loc'])}: {one['msg']}"
            for one in error.errors()
        )
        return _error_reply(InvalidRequestError.status, InvalidRequestError.code, message)

    @app.exception_handler(psycopg.OperationalError)
    def reply_to_a_store_that_cannot_be_reached(
        request: Request, error: psycopg.OperationalError
    ) -> JSONResponse:
        # `OperationalError` is what psycopg and its pool raise when a connection
        # cannot be made or is lost. It also covers other failures of the server,
        # such as a cancelled query, and this does not tell them apart: all are
        # answered 503. The error's text goes to the log and not into the reply,
        # since it can name the host and the user.
        logger.error("Postgres cannot be reached: %s", error)
        return _error_reply(
            STORE_UNAVAILABLE_STATUS, STORE_UNAVAILABLE_CODE, "Postgres cannot be reached"
        )
