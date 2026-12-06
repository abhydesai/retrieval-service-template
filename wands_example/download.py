"""Download the full WANDS data set into a folder beside the repo.

Run with `uv run python -m wands_example.download`. It downloads 96 MB.
"""

from pathlib import Path

import httpx2

# The last commit of github.com/wayfair/WANDS, pinned so that a run is repeatable.
WANDS_COMMIT = "3b74dcf4ba29ab8ff3e6a50b5b09fc627cb882b5"
WANDS_URL = f"https://raw.githubusercontent.com/wayfair/WANDS/{WANDS_COMMIT}/dataset"
WANDS_FILES = ("product.csv", "query.csv", "label.csv")
FULL_SET_FOLDER = Path(__file__).parent.parent.parent / "wands-data"


def download_wands(folder: Path = FULL_SET_FOLDER) -> None:
    """Write the three files of the data set into a folder, replacing what is there.

    An error of the network or of the disk is not caught: it stops the download, and
    a file may then be left part written.
    """
    folder.mkdir(parents=True, exist_ok=True)
    for name in WANDS_FILES:
        with httpx2.stream("GET", f"{WANDS_URL}/{name}", follow_redirects=True) as reply:
            reply.raise_for_status()
            with (folder / name).open("wb") as file:
                for piece in reply.iter_bytes():
                    file.write(piece)
        print(f"{folder / name}: {(folder / name).stat().st_size:,} bytes")


if __name__ == "__main__":
    download_wands()
