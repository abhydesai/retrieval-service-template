"""The name tagger over a made-up model. No test loads GLiNER."""

from typing import Any

from retrieval_service.gliner_name_tagger import GlinerNameTagger


class ModelThatTagsAcme:
    """A made-up model: it finds "Acme" and records what it was asked for."""

    def __init__(self) -> None:
        self.asked: list[tuple[str, list[str], float]] = []

    def predict_entities(
        self, text: str, labels: list[str], threshold: float
    ) -> list[dict[str, Any]]:
        self.asked.append((text, labels, threshold))
        if "Acme" not in text:
            return []
        start = text.index("Acme")
        return [
            {"text": "Acme", "label": labels[0], "start": start, "end": start + 4},
        ]


def test_the_tagger_asks_the_model_for_the_labels_and_threshold_of_the_settings() -> None:
    model = ModelThatTagsAcme()
    tagger = GlinerNameTagger(model, ["brand", "maker"], 0.7)

    tagger.tag("an Acme desk lamp")

    assert model.asked == [("an Acme desk lamp", ["brand", "maker"], 0.7)]


def test_the_tagger_gives_each_name_as_the_query_writes_it() -> None:
    tagger = GlinerNameTagger(ModelThatTagsAcme(), ["brand"], 0.5)

    assert tagger.tag("an Acme desk lamp") == ["Acme"]
    assert tagger.tag("a desk lamp") == []
