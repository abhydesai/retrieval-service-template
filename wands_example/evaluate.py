"""Run the evaluation on the WANDS example, in process, and print its report.

Run with `uv run python -m wands_example.evaluate`, with Postgres running and the two
environment variables of the server set. It evaluates the mini set, or the full set
when given its folder. No server is started. The collection it evaluates in is deleted
first, so `--collection` must not name a collection whose documents are to be kept.
"""

import argparse
import logging
import time
from pathlib import Path

from retrieval_service.evaluation.render_report import render_report
from retrieval_service.evaluation.run_evaluation import (
    DataSet,
    load_data_set,
    run_evaluation,
)
from retrieval_service.fastembed_embedder import FastembedEmbedder
from retrieval_service.gliner_name_tagger import load_gliner_name_tagger
from retrieval_service.service_wiring import build_service, read_environment
from wands_example.read_wands import (
    MINI_SET_FOLDER,
    read_documents,
    read_grades,
    read_queries,
)


def evaluate_wands(folder: Path, collection_name: str) -> None:
    """Load a folder of the data set into a collection of its own and print the report.

    A collection of that name is deleted first. An error of the start, of the load or
    of a search is not caught: it stops the run with the error of what raised it.
    """
    settings, database_url = read_environment()
    name_tagger = load_gliner_name_tagger(settings.name_tagger)
    service, store = build_service(
        settings, database_url, FastembedEmbedder(), name_tagger
    )
    try:
        data_set = DataSet(
            read_documents(folder), read_queries(folder), read_grades(folder)
        )
        started = time.perf_counter()
        load_data_set(service, collection_name, data_set.documents)
        loaded = time.perf_counter()
        report = run_evaluation(service, collection_name, data_set)
        ended = time.perf_counter()
    finally:
        store.close()
    print(render_report(report))
    print(
        f"\nThe load took {loaded - started:,.0f} seconds"
        f" and the queries {ended - loaded:,.0f} seconds."
    )


def main() -> None:
    """Read the folder and the collection from the command line, and evaluate."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", nargs="?", type=Path, default=MINI_SET_FOLDER)
    parser.add_argument(
        "--collection",
        default="wands-evaluation",
        help="the collection to evaluate in; one of this name is deleted first",
    )
    arguments = parser.parse_args()
    # Shows the load's progress, which takes most of the time on the full set.
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    evaluate_wands(arguments.folder, arguments.collection)


if __name__ == "__main__":
    main()
