"""The embedder: `bge-small-en-v1.5`, run on this machine through fastembed."""

from collections.abc import Sequence

from fastembed import TextEmbedding

MODEL_NAME = "BAAI/bge-small-en-v1.5"


class FastembedEmbedder:
    """An `Embedder` over a fastembed model.

    Making one downloads the model's file the first time, into fastembed's cache.
    The vectors are returned as fastembed gives them. It scales this model's vectors
    to unit norm, and it cuts a text at the model's 512 tokens with no error. For
    another model, check both in fastembed's list of models.
    """

    def __init__(self, model_name: str = MODEL_NAME) -> None:
        self.model_name = model_name
        self._model = TextEmbedding(model_name)
        self.vector_length: int = self._model.embedding_size

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        """One vector per text, in the order of the texts."""
        return [vector.tolist() for vector in self._model.embed(list(texts))]

    def embed_query(self, text: str) -> list[float]:
        """The vector of a query. For this model it is the vector of the same text as
        a document; fastembed prepares the two differently for models that need it."""
        return next(iter(self._model.query_embed(text))).tolist()
