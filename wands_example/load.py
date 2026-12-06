"""Fill a running server with the WANDS example, over HTTP as a caller would.

Run with `uv run python -m wands_example.load`, after the server is started. It loads
the mini set, or the full set when given its folder.
"""

import argparse
from collections.abc import Sequence
from dataclasses import asdict
from pathlib import Path

import httpx2

from retrieval_service.retrieval_types import Document
from wands_example.read_wands import MINI_SET_FOLDER, read_documents

# The limit of one upsert.
DOCUMENTS_IN_ONE_REQUEST = 1_000
# One request embeds up to 1,000 documents. That took 50 seconds on a laptop, and the
# wait leaves room for a slower machine.
SECONDS_TO_WAIT_FOR_A_REPLY = 600


def load_documents(
    client: httpx2.Client, collection: str, documents: Sequence[Document]
) -> int:
    """Send the documents to a collection in batches, and return how many were sent.

    The collection is created, or used as it is when it exists, so a second run
    replaces the same documents. Any other reply than the ones expected stops the
    load with the client's error, and the batches already sent stay written.
    """
    created = client.post("/collections", json={"name": collection})
    if created.status_code != httpx2.codes.CONFLICT:
        created.raise_for_status()
    for start in range(0, len(documents), DOCUMENTS_IN_ONE_REQUEST):
        batch = documents[start : start + DOCUMENTS_IN_ONE_REQUEST]
        reply = client.post(
            f"/collections/{collection}/documents",
            json={"documents": [asdict(document) for document in batch]},
        )
        reply.raise_for_status()
        print(f"{start + len(batch):,} of {len(documents):,} documents sent")
    return len(documents)


def main() -> None:
    """Read the folder, the server and the collection from the command line, and load."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", nargs="?", type=Path, default=MINI_SET_FOLDER)
    parser.add_argument("--server", default="http://127.0.0.1:8000")
    parser.add_argument("--collection", default="wands")
    arguments = parser.parse_args()
    documents = read_documents(arguments.folder)
    with httpx2.Client(
        base_url=arguments.server, timeout=SECONDS_TO_WAIT_FOR_A_REPLY
    ) as client:
        load_documents(client, arguments.collection, documents)


if __name__ == "__main__":
    main()
