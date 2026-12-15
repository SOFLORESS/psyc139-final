"""Voyage AI text embeddings, called over HTTPS with the standard library.

Jobs are embedded as documents (title, description and tasks) and a student's
calling statement as a query, so the two can be compared by cosine similarity
in pgvector. Every response is checked before it is used.

Batches stay under Voyage's lowest rate limits (accounts without a payment
method get 3 requests and 10K tokens a minute). Callers can also pace
requests to a requests- and tokens-per-minute budget. A rate-limited request
(HTTP 429), a server error or a network error is retried after the wait
Voyage asks for, or with exponential backoff.
"""

import json
import os
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Iterator, Sequence
from typing import Literal

VOYAGE_URL = "https://api.voyageai.com/v1/embeddings"
MODEL = "voyage-4"
DIMENSIONS = 1024  # must match the vector(...) column in the database
BATCH_SIZE = 64  # most texts in one request
BATCH_TOKENS = 8_000  # most estimated tokens in one request, under 10K a minute
MAX_RETRIES = 8
FIRST_WAIT = 20.0  # seconds before the first retry, doubled each time
MAX_WAIT = 120.0
RETRY_STATUSES = {429, 500, 502, 503, 504}

InputType = Literal["document", "query"]
Post = Callable[[str, dict, dict], dict]


class EmbeddingError(RuntimeError):
    """Voyage failed, or returned something other than one vector per input."""


def _post(url: str, headers: dict, body: dict) -> dict:
    req = urllib.request.Request(
        url, data=json.dumps(body).encode(), headers=headers, method="POST"
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.load(resp)


def estimate_tokens(text: str) -> int:
    """A high estimate of a text's tokens (English runs about 4 characters each)."""
    return len(text) // 3 + 1


def batches(texts: Sequence[str]) -> Iterator[tuple[int, list[str]]]:
    """Split texts into (start index, batch) pairs that fit BATCH_SIZE and
    BATCH_TOKENS. A single text over BATCH_TOKENS goes in a batch alone."""
    start, batch, tokens = 0, [], 0
    for i, text in enumerate(texts):
        cost = estimate_tokens(text)
        if batch and (len(batch) == BATCH_SIZE or tokens + cost > BATCH_TOKENS):
            yield start, batch
            start, batch, tokens = i, [], 0
        batch.append(text)
        tokens += cost
    if batch:
        yield start, batch


def _retry_wait(error: urllib.error.HTTPError, attempt: int) -> float:
    """Seconds to wait: Voyage's Retry-After if given, else exponential backoff."""
    header = error.headers.get("Retry-After") if error.headers else None
    try:
        return min(MAX_WAIT, max(0.0, float(header)))
    except (TypeError, ValueError):
        return min(MAX_WAIT, FIRST_WAIT * 2**attempt)


def _post_with_retry(
    post: Post, headers: dict, body: dict, sleep: Callable[[float], None]
) -> dict:
    for attempt in range(MAX_RETRIES + 1):
        try:
            return post(VOYAGE_URL, headers, body)
        except urllib.error.HTTPError as error:
            if error.code not in RETRY_STATUSES or attempt == MAX_RETRIES:
                raise EmbeddingError(
                    f"Voyage request failed: HTTP {error.code} {error.reason}"
                ) from error
            wait = _retry_wait(error, attempt)
            problem = f"HTTP {error.code}"
        except (urllib.error.URLError, TimeoutError) as error:
            if attempt == MAX_RETRIES:
                raise EmbeddingError(f"Could not reach Voyage: {error}") from error
            wait = min(MAX_WAIT, FIRST_WAIT * 2**attempt)
            problem = "a network error"
        print(f"Voyage returned {problem}; retrying in {wait:.0f}s.")
        sleep(wait)
    raise AssertionError("unreachable")


def embed_batches(
    texts: Sequence[str],
    input_type: InputType,
    api_key: str | None = None,
    post: Post | None = None,
    sleep: Callable[[float], None] = time.sleep,
    requests_per_minute: float | None = None,
    tokens_per_minute: float | None = None,
    clock: Callable[[], float] = time.monotonic,
) -> Iterator[tuple[int, list[list[float]]]]:
    """Embed texts batch by batch, yielding (start index, vectors) as each
    batch succeeds, so a caller can save progress before the next request.

    With requests_per_minute or tokens_per_minute, waits between requests so
    the run stays under that budget (tokens counted with estimate_tokens).
    """
    api_key = api_key or os.environ.get("VOYAGE_API_KEY")
    if not api_key:
        raise EmbeddingError("VOYAGE_API_KEY is not set.")
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    post = post or _post
    next_allowed = clock()
    for start, batch in batches(texts):
        wait = next_allowed - clock()
        if wait > 0:
            sleep(wait)
        interval = 0.0
        if requests_per_minute:
            interval = 60.0 / requests_per_minute
        if tokens_per_minute:
            tokens = sum(estimate_tokens(t) for t in batch)
            interval = max(interval, 60.0 * tokens / tokens_per_minute)
        next_allowed = clock() + interval
        body = {
            "input": batch,
            "model": MODEL,
            "input_type": input_type,
            "output_dimension": DIMENSIONS,
        }
        response = _post_with_retry(post, headers, body, sleep)
        yield start, _validate(response, len(batch))


def embed(
    texts: Sequence[str],
    input_type: InputType,
    api_key: str | None = None,
    post: Post | None = None,
    sleep: Callable[[float], None] = time.sleep,
) -> list[list[float]]:
    """Embed texts. Returns one DIMENSIONS-long vector per text, in order."""
    vectors: list[list[float]] = []
    for _, batch in embed_batches(texts, input_type, api_key, post, sleep):
        vectors.extend(batch)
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
