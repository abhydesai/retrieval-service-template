"""The types a caller and the parts of the service pass to each other."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Literal

# How many results a vector search and a search by words each give, before the guards.
RESULTS_PER_SEARCH = 100

type MetadataScalar = str | int | float | bool
type MetadataValue = MetadataScalar | list[MetadataScalar]
type SearchMode = Literal["vector", "bm25", "hybrid"]
type GuardSetting = Literal["remove", "rank_first", "off"]


@dataclass(frozen=True)
class Document:
    """A text with an id and metadata, as it is stored in a collection."""

    id: str
    text: str
    metadata: Mapping[str, MetadataValue] = field(default_factory=dict)


@dataclass(frozen=True)
class Collection:
    """A named set of documents, with the model and the length of its vectors."""

    name: str
    embedding_model: str
    vector_length: int
    document_count: int


@dataclass(frozen=True)
class DocumentToStore:
    """A document with what the write path made from its text, as the store takes it."""

    document: Document
    embedding: Sequence[float]
    word_counts: Mapping[str, int]


@dataclass(frozen=True)
class SearchRequest:
    """One search. A guard that is None follows the settings."""

    query: str
    mode: SearchMode
    k: int = 10
    filter: Mapping[str, MetadataScalar] = field(default_factory=dict)
    include_metadata: bool = False
    number_guard: GuardSetting | None = None
    name_guard: GuardSetting | None = None


@dataclass(frozen=True)
class SearchResult:
    """One document a search found. `metadata` is set when the request asked for it."""

    id: str
    score: float
    text: str
    metadata: Mapping[str, MetadataValue] | None = None


@dataclass(frozen=True)
class GuardReport:
    """What the guards read in a query, and how many results did not pass each one."""

    numbers: Sequence[str]
    names: Sequence[str]
    removed_by_number_guard: int = 0
    ranked_lower_by_number_guard: int = 0
    removed_by_name_guard: int = 0
    ranked_lower_by_name_guard: int = 0


@dataclass(frozen=True)
class SearchReply:
    """The results of a search and the report of its guards."""

    results: Sequence[SearchResult]
    guards: GuardReport
