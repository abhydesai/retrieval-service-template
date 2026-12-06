"""The app the server runs: the service built from the environment, with its models.

Start it with `uv run uvicorn --factory retrieval_service.start_server:create_server_app`.
"""

from fastapi import FastAPI

from retrieval_service.create_app import create_app
from retrieval_service.fastembed_embedder import FastembedEmbedder
from retrieval_service.gliner_name_tagger import load_gliner_name_tagger
from retrieval_service.service_settings import ServiceSettings
from retrieval_service.service_wiring import build_service, read_environment
from retrieval_service.swap_points import Embedder, NameTagger


def create_server_app() -> FastAPI:
    """The app over the built embedder and, when it is installed, the name tagger.

    An error of the start is not caught here: a variable that is not set, a settings
    file that is refused, a model that cannot be downloaded or loaded, a Postgres that
    cannot be reached. Each stops the start with the error of what raised it.
    """
    # The environment is read first, so a variable that is not set stops the start
    # before a model is loaded.
    settings, database_url = read_environment()
    name_tagger = load_gliner_name_tagger(settings.name_tagger)
    return create_app_over(settings, database_url, FastembedEmbedder(), name_tagger)


def create_app_over(
    settings: ServiceSettings,
    database_url: str,
    embedder: Embedder,
    name_tagger: NameTagger | None,
) -> FastAPI:
    """The app over given parts, which closes its store when the server stops."""
    service, store = build_service(settings, database_url, embedder, name_tagger)
    return create_app(service, at_shutdown=store.close)
