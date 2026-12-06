"""The name tagger: GLiNER small, used only when the extra `ner` is installed."""

import importlib
import importlib.util
from collections.abc import Sequence
from typing import Any, Protocol

from retrieval_service.service_settings import NameTaggerSettings

MODEL_NAME = "urchade/gliner_small-v2.1"


class _EntityModel(Protocol):
    """What the tagger calls on a GLiNER model."""

    def predict_entities(
        self, text: str, labels: list[str], threshold: float
    ) -> list[dict[str, Any]]: ...


class GlinerNameTagger:
    """A `NameTagger` that asks a GLiNER model for the labels of the settings."""

    def __init__(
        self, model: _EntityModel, labels: Sequence[str], threshold: float
    ) -> None:
        self._model = model
        self._labels = list(labels)
        self._threshold = threshold

    def tag(self, query: str) -> list[str]:
        """The names in a query, each as it is written there."""
        found = self._model.predict_entities(
            query, self._labels, threshold=self._threshold
        )
        return [one["text"] for one in found]


def load_gliner_name_tagger(settings: NameTaggerSettings) -> GlinerNameTagger | None:
    """The tagger, or None when the extra `ner` is not installed.

    Loading downloads the model's file the first time, into the Hugging Face cache.
    """
    if importlib.util.find_spec("gliner") is None:
        return None
    # Imported by name: the checks run without the extra, where an `import gliner`
    # would not resolve.
    gliner = importlib.import_module("gliner")
    model = gliner.GLiNER.from_pretrained(MODEL_NAME)
    return GlinerNameTagger(model, settings.labels, settings.threshold)
