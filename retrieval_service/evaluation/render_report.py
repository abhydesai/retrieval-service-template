"""The report of an evaluation as text: Markdown tables under plain headings."""

from collections.abc import Sequence

from retrieval_service.evaluation.ranking_metrics import MeanScores
from retrieval_service.evaluation.run_evaluation import (
    EvaluationReport,
    GuardComparison,
)

SCORE_HEADINGS = (
    "NDCG at 10",
    "Precision at 10",
    "Labelled share",
    "Queries",
    "Left out",
)


def render_report(report: EvaluationReport) -> str:
    """The means of each way, the differences of each pair, and the guards' tables."""
    parts = [
        "Mean scores of each way of searching",
        _table(
            ("Way", *SCORE_HEADINGS),
            [(way, *_score_cells(means)) for way, means in report.means.items()],
        ),
        "Difference of the mean NDCG at 10 of each pair of ways",
        _table(
            ("Pair", "Difference", "95% range", "The range holds 0"),
            [
                (
                    f"{first} minus {second}",
                    f"{one.difference:+.3f}",
                    f"{one.low:+.3f} to {one.high:+.3f}",
                    "yes" if one.holds_zero() else "no",
                )
                for (first, second), one in report.differences.items()
            ],
        ),
        *_guard_parts("number guard", "a number", report.number_guard),
    ]
    if report.name_guard is not None:
        parts += _guard_parts("name guard", "a name", report.name_guard)
    return "\n\n".join(parts)


def _guard_parts(
    guard: str, what_it_reads: str, comparison: GuardComparison
) -> list[str]:
    heading = (
        f"The {comparison.queries} queries in which the {guard} read {what_it_reads}"
    )
    rows = [
        (setting, way, *_score_cells(means))
        for setting, of_ways in comparison.means.items()
        for way, means in of_ways.items()
    ]
    return [heading, _table((f"The {guard} set to", "Way", *SCORE_HEADINGS), rows)]


def _score_cells(means: MeanScores) -> tuple[str, ...]:
    return (
        f"{means.ndcg:.3f}",
        f"{means.precision:.3f}",
        f"{means.labelled_share:.3f}",
        str(means.queries),
        str(means.left_out),
    )


def _table(headings: Sequence[str], rows: Sequence[Sequence[str]]) -> str:
    lines = [headings, ["---"] * len(headings), *rows]
    return "\n".join("| " + " | ".join(line) + " |" for line in lines)
