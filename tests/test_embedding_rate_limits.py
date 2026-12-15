import email.message
import urllib.error

import pytest

import src.embeddings as emb
from scripts.embed_jobs import embed_rows
from src.embeddings import (
    BATCH_SIZE,
    BATCH_TOKENS,
    DIMENSIONS,
    MAX_RETRIES,
    EmbeddingError,
    batches,
    embed,
    estimate_tokens,
)


def http_error(code, retry_after=None):
    headers = email.message.Message()
    if retry_after is not None:
        headers["Retry-After"] = retry_after
    return urllib.error.HTTPError(emb.VOYAGE_URL, code, "error", headers, None)


def ok(body):
    return {
        "data": [
            {"index": i, "embedding": [0.5] * DIMENSIONS}
            for i in range(len(body["input"]))
        ]
    }


def flaky(errors):
    """A fake Voyage that raises each error in turn, then succeeds."""
    calls = []

    def post(url, headers, body):
        calls.append(body)
        if errors:
            raise errors.pop(0)
        return ok(body)

    return post, calls


def test_batches_respect_token_budget():
    text = "x" * 3000  # about 1,000 tokens
    per_batch = BATCH_TOKENS // estimate_tokens(text)
    sizes = [len(b) for _, b in batches([text] * 20)]
    assert all(s <= per_batch for s in sizes)
    assert sum(sizes) == 20
    assert all(
        sum(estimate_tokens(t) for t in b) <= BATCH_TOKENS
        for _, b in batches([text] * 20)
    )


def test_batches_cap_count_and_report_start():
    starts = [(s, len(b)) for s, b in batches(["a"] * (BATCH_SIZE + 5))]
    assert starts == [(0, BATCH_SIZE), (BATCH_SIZE, 5)]


def test_oversized_text_gets_its_own_batch():
    big = "x" * (BATCH_TOKENS * 4)
    assert [len(b) for _, b in batches(["a", big, "b"])] == [1, 1, 1]


def test_rate_limit_is_retried_after_retry_after():
    post, calls = flaky([http_error(429, "7"), http_error(503)])
    waits = []
    vectors = embed(["a", "b"], "document", api_key="k", post=post, sleep=waits.append)
    assert len(vectors) == 2
    assert len(calls) == 3
    assert waits == [7.0, emb.FIRST_WAIT * 2]  # Retry-After, then backoff


def test_backoff_is_capped():
    post, _ = flaky([http_error(429) for _ in range(MAX_RETRIES)])
    waits = []
    embed(["a"], "document", api_key="k", post=post, sleep=waits.append)
    assert len(waits) == MAX_RETRIES
    assert max(waits) == emb.MAX_WAIT


def test_gives_up_after_max_retries():
    post, calls = flaky([http_error(429) for _ in range(MAX_RETRIES + 1)])
    with pytest.raises(EmbeddingError, match="429"):
        embed(["a"], "document", api_key="k", post=post, sleep=lambda s: None)
    assert len(calls) == MAX_RETRIES + 1


def test_network_errors_are_retried():
    post, calls = flaky([urllib.error.URLError("reset"), TimeoutError()])
    embed(["a"], "document", api_key="k", post=post, sleep=lambda s: None)
    assert len(calls) == 3


def test_client_errors_are_not_retried():
    post, calls = flaky([http_error(401)])
    with pytest.raises(EmbeddingError, match="401"):
        embed(["a"], "document", api_key="k", post=post, sleep=lambda s: None)
    assert len(calls) == 1


def test_requests_are_paced_to_budget():
    now = [0.0]
    waits = []

    def sleep(seconds):
        waits.append(seconds)
        now[0] += seconds

    post, calls = flaky([])
    text = "x" * 2999  # estimated at exactly 1,000 tokens
    embed_args = {"api_key": "k", "post": post, "sleep": sleep, "clock": lambda: now[0]}
    list(
        emb.embed_batches(
            [text] * 16, "document", tokens_per_minute=8_000, **embed_args
        )
    )
    # Two batches of 8 texts (8,000 tokens): the second waits a full minute.
    assert len(calls) == 2
    assert waits == [60.0]

    waits.clear()
    calls.clear()
    list(
        emb.embed_batches(["a"] * 130, "document", requests_per_minute=3, **embed_args)
    )
    assert len(calls) == 3
    assert waits == [20.0, 20.0]


def test_no_pacing_by_default():
    post, _ = flaky([])
    waits = []
    embed(["a"] * 200, "document", api_key="k", post=post, sleep=waits.append)
    assert waits == []


class FakeConn:
    def __init__(self):
        self.saved, self.pending, self.commits = [], [], 0

    def cursor(self):
        conn = self

        class Cursor:
            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return False

            def executemany(self, sql, params):
                conn.pending.extend(code for _, code in params)

        return Cursor()

    def commit(self):
        self.saved.extend(self.pending)
        self.pending = []
        self.commits += 1


def rows(n):
    return [(f"11-10{i:02d}.00", f"Job {i}", "x" * 3000, []) for i in range(n)]


def test_embed_rows_commits_each_batch(monkeypatch):
    post, _ = flaky([])
    monkeypatch.setattr(emb, "_post", post)
    monkeypatch.setenv("VOYAGE_API_KEY", "k")
    conn = FakeConn()
    assert embed_rows(conn, rows(20)) == 20
    assert conn.commits > 1
    assert len(conn.saved) == 20


def test_embed_rows_keeps_saved_batches_when_voyage_fails(monkeypatch):
    calls = []

    def post(url, headers, body):
        calls.append(body)
        if len(calls) > 1:
            raise http_error(400)
        return ok(body)

    monkeypatch.setattr(emb, "_post", post)
    monkeypatch.setenv("VOYAGE_API_KEY", "k")
    conn = FakeConn()
    done = embed_rows(conn, rows(20))
    assert 0 < done < 20
    assert conn.saved == [r[0] for r in rows(20)[:done]]
    assert conn.pending == []
