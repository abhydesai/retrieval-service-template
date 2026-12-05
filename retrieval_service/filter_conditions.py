"""A filter as the conditions of a query."""

import json
from collections.abc import Mapping
from typing import LiteralString

from retrieval_service.retrieval_types import MetadataScalar

# `@>` on jsonb is true for an equal value and for a list that holds the value. It keeps
# the kind of value: the number 5 is not the text "5", and true is not 1.
CONDITION: LiteralString = "metadata -> %s @> %s::jsonb"


def filter_conditions(
    filter: Mapping[str, MetadataScalar],
) -> tuple[list[LiteralString], list[str]]:
    """One condition per key of a filter, and the parameters the conditions take."""
    conditions: list[LiteralString] = []
    parameters: list[str] = []
    for key, value in filter.items():
        conditions.append(CONDITION)
        parameters += [key, json.dumps(value)]
    return conditions, parameters
