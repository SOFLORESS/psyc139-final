"""Voyage AI text embeddings, called over HTTPS with the standard library.

Jobs are embedded as documents (title, description and tasks) and a student's
calling statement as a query, so the two can be compared by cosine similarity
in pgvector. Every response is checked before it is used.
"""

import json
import os
import urllib.request
from collections.abc import Callable, Sequence
from typing import Literal

VOYAGE_URL = "https://api.voyageai.com/v1/embeddings"
MODEL = "voyage-4"
DIMENSIONS = 1024  # must match the vector(...) column in the database
BATCH_SIZE = 64

InputType = Literal["document", "query"]
Post = Callable[[str, dict, dict], dict]


class EmbeddingError(RuntimeError):
    """Voyage returned something other than one vector per input."""


def _post(url: str, headers: dict, body: dict) -> dict:
    req = urllib.request.Request(
        url, data=json.dumps(body).encode(), headers=headers, method="POST"
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.load(resp)


def embed(
    texts: Sequence[str],
    input_type: InputType,
    api_key: str | None = None,
    post: Post = _post,
) -> list[list[float]]:
    """Embed texts in batches. Returns one DIMENSIONS-long vector per text, in order."""
    api_key = api_key or os.environ.get("VOYAGE_API_KEY")
    if not api_key:
        raise EmbeddingError("VOYAGE_API_KEY is not set.")
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    vectors: list[list[float]] = []
    for start in range(0, len(texts), BATCH_SIZE):
        batch = list(texts[start : start + BATCH_SIZE])
        body = {
            "input": batch,
            "model": MODEL,
            "input_type": input_type,
            "output_dimension": DIMENSIONS,
        }
        vectors.extend(_validate(post(VOYAGE_URL, headers, body), len(batch)))
    return vectors


def _validate(response: object, expected: int) -> list[list[float]]:
    """Check a Voyage response and return its vectors in input order."""
    data = response.get("data") if isinstance(response, dict) else None
    if not isinstance(data, list) or len(data) != expected:
        raise EmbeddingError(f"Expected {expected} embeddings in the response.")
    by_index: dict[int, list[float]] = {}
    for item in data:
        index = item.get("index") if isinstance(item, dict) else None
        vector = item.get("embedding") if isinstance(item, dict) else None
        if (
            not isinstance(index, int)
            or not 0 <= index < expected
            or index in by_index
            or not isinstance(vector, list)
            or len(vector) != DIMENSIONS
            or not all(
                isinstance(x, int | float) and not isinstance(x, bool) for x in vector
            )
        ):
            raise EmbeddingError("Malformed embedding in the response.")
        by_index[index] = [float(x) for x in vector]
    return [by_index[i] for i in range(expected)]


def to_pgvector(vector: Sequence[float]) -> str:
    """Format a vector as a pgvector literal, e.g. '[0.1,0.2]'."""
    return "[" + ",".join(repr(float(x)) for x in vector) + "]"
