"""The evaluation: a data set loaded into a collection, each query run in the three ways
of searching, and the report of their scores against the labels."""

import logging
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from itertools import combinations
from typing import Literal

from retrieval_service.evaluation.ranking_metrics import (
    CUT,
    MeanScores,
    RankingScores,
    mean_scores,
    score_ranking,
)
from retrieval_service.evaluation.resample_queries import (
    DifferenceWithRange,
    range_on_difference,
)
from retrieval_service.retrieval_service import MOST_IN_ONE_REQUEST, RetrievalService
from retrieval_service.retrieval_types import (
    Document,
    GuardSetting,
    SearchMode,
    SearchRequest,
)

logger = logging.getLogger(__name__)

WAYS: tuple[SearchMode, ...] = ("vector", "bm25", "hybrid")
GUARD_SETTINGS: tuple[GuardSetting, ...] = ("remove", "rank_first", "off")

type Guard = Literal["number_guard", "name_guard"]


@dataclass(frozen=True)
class DataSet:
    """What a data set's reader gives: the documents, the text of each query by its id,
    and for each query's id the grade of each labelled document by the document's id."""

    documents: Sequence[Document]
    queries: Mapping[str, str]
    grades: Mapping[str, Mapping[str, int]]


@dataclass(frozen=True)
class GuardComparison:
    """The scores of the queries in which one guard read something, by its setting."""

    queries: int
    means: Mapping[GuardSetting, Mapping[SearchMode, MeanScores]]


@dataclass(frozen=True)
class EvaluationReport:
    """The means of each way, the differences of each pair, and the guards' comparisons.

    `name_guard` is None when no name tagger is installed.
    """

    means: Mapping[SearchMode, MeanScores]
    differences: Mapping[tuple[SearchMode, SearchMode], DifferenceWithRange]
    number_guard: GuardComparison
    name_guard: GuardComparison | None


def load_data_set(
    service: RetrievalService, collection_name: str, documents: Sequence[Document]
) -> None:
    """Make the collection anew and write the documents, a full upsert at a time.

    A collection of that name is deleted first, so that the scores are of these
    documents and of no others.
    """
    if any(held.name == collection_name for held in service.list_collections()):
        service.delete_collection(collection_name)
    service.create_collection(collection_name)
    for start in range(0, len(documents), MOST_IN_ONE_REQUEST):
        batch = documents[start : start + MOST_IN_ONE_REQUEST]
        service.upsert_documents(collection_name, batch)
        logger.info("%d of %d documents loaded", start + len(batch), len(documents))


def run_evaluation(
    service: RetrievalService, collection_name: str, data_set: DataSet
) -> EvaluationReport:
    """Run every query of the data set in each way and score the first 10 results.

    The guards are as the service's settings give them, except in the two comparisons
    of a guard's settings. An error of a search is not caught and stops the run. A
    data set in which no query has a label above grade 0 has nothing to compare, and
    the range on a difference refuses it with a `ValueError`.
    """
    evaluation = _Evaluation(service, collection_name, data_set)
    scores = {way: evaluation.score(data_set.queries, way) for way in WAYS}
    # A query is left out for its labels alone, so the three lists hold the same
    # queries in the same order.
    ndcg = {way: [one.ndcg for one in scores[way] if one is not None] for way in WAYS}
    return EvaluationReport(
        means={way: mean_scores(scores[way]) for way in WAYS},
        differences={
            (first, second): range_on_difference(ndcg[first], ndcg[second])
            for first, second in combinations(WAYS, 2)
        },
        number_guard=evaluation.compare_settings_of("number_guard"),
        name_guard=(
            evaluation.compare_settings_of("name_guard")
            if service.has_name_tagger
            else None
        ),
    )


@dataclass(frozen=True)
class _Evaluation:
    service: RetrievalService
    collection_name: str
    data_set: DataSet

    def score(
        self,
        query_ids: Iterable[str],
        way: SearchMode,
        guard: Guard | None = None,
        setting: GuardSetting | None = None,
    ) -> list[RankingScores | None]:
        """The scores of each query's first 10 results, with one guard set if named."""
        scores = []
        for query_id in query_ids:
            request = _request(self.data_set.queries[query_id], way, CUT, guard, setting)
            results = self.service.search(self.collection_name, request).results
            grades = self.data_set.grades.get(query_id, {})
            scores.append(score_ranking([result.id for result in results], grades))
        return scores

    def compare_settings_of(self, guard: Guard) -> GuardComparison:
        """The means under each setting of a guard, over the queries the guard reads.

        The other guard stays as the service's settings give it.
        """
        query_ids = self._queries_read_by(guard)
        return GuardComparison(
            queries=len(query_ids),
            means={
                setting: {
                    way: mean_scores(self.score(query_ids, way, guard, setting))
                    for way in WAYS
                }
                for setting in GUARD_SETTINGS
            },
        )

    def _queries_read_by(self, guard: Guard) -> list[str]:
        # The service says what a guard read only in the reply to a search, so each
        # query is searched by words once, for one result, with the guard on.
        read = []
        for query_id, query in self.data_set.queries.items():
            request = _request(query, "bm25", 1, guard, "remove")
            report = self.service.search(self.collection_name, request).guards
            if report.numbers if guard == "number_guard" else report.names:
                read.append(query_id)
        return read


def _request(
    query: str,
    way: SearchMode,
    k: int,
    guard: Guard | None,
    setting: GuardSetting | None,
) -> SearchRequest:
    return SearchRequest(
        query,
        way,
        k,
        number_guard=setting if guard == "number_guard" else None,
        name_guard=setting if guard == "name_guard" else None,
    )
