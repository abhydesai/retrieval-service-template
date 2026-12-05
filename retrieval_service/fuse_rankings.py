"""Reciprocal rank fusion: join several rankings of document ids into one."""

from collections import defaultdict
from collections.abc import Sequence

RANK_CONSTANT = 60


def fuse_rankings(rankings: Sequence[Sequence[str]]) -> list[tuple[str, float]]:
    """The ids of all rankings with their fused scores, best first, then by id."""
    fused: defaultdict[str, float] = defaultdict(float)
    for ranking in rankings:
        for rank, document_id in enumerate(ranking, start=1):
            fused[document_id] += 1 / (RANK_CONSTANT + rank)
    return sorted(
        fused.items(), key=lambda id_and_score: (-id_and_score[1], id_and_score[0])
    )
