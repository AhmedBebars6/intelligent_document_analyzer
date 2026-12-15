"""Small local hash vectors for document search; no model server is needed."""
import hashlib
import math
import re
from collections import Counter
from functools import lru_cache

from langchain_core.embeddings import Embeddings

VECTOR_SIZE = 4096
_TOKEN_RE = re.compile(r"\w+", re.UNICODE)


class LocalHashEmbeddings(Embeddings):
    """Turn words and adjacent word pairs into normalized deterministic vectors."""

    @staticmethod
    def _embed(text: str) -> list[float]:
        tokens = _TOKEN_RE.findall(text.casefold())
        features = Counter(tokens)
        features.update(f"{left} {right}" for left, right in zip(tokens, tokens[1:]))
        vector = [0.0] * VECTOR_SIZE

        for feature, count in features.items():
            digest = hashlib.blake2b(feature.encode("utf-8"), digest_size=8).digest()
            value = int.from_bytes(digest, "little")
            index = value % VECTOR_SIZE
            sign = -1.0 if value & (1 << 63) else 1.0
            vector[index] += sign * (1.0 + math.log(count))

        magnitude = math.sqrt(sum(value * value for value in vector))
        if magnitude:
            vector = [value / magnitude for value in vector]
        return vector

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._embed(text) for text in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._embed(text)


@lru_cache(maxsize=1)
def get_embeddings() -> LocalHashEmbeddings:
    return LocalHashEmbeddings()
