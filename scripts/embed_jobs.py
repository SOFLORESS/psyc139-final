"""Embed every imported occupation for calling fit, with Voyage AI.

Run from the project root, after scripts.import_onet:

    python -m scripts.embed_jobs          # only jobs without an embedding
    python -m scripts.embed_jobs --all    # re-embed every job

Each batch is saved as soon as Voyage returns it, so if a run stops (rate
limit, network), running it again picks up where it left off.

Requests are paced to Voyage's lowest limits by default (3 requests and 10K
tokens a minute, for accounts without a payment method), so a full run of
about 900 jobs takes close to an hour. With a payment method on the Voyage
account, the limits are much higher; raise the pace to match, e.g.

    python -m scripts.embed_jobs --requests-per-minute 1000 --tokens-per-minute 1000000

Needs DATABASE_URL and VOYAGE_API_KEY. Adds the pgvector extension and an
`embedding` column to `occupations` if they are missing; never deletes rows.
"""

import argparse
import os
import sys

from src.embeddings import DIMENSIONS, EmbeddingError, embed_batches, to_pgvector
from src.schema.profile import job_text

SETUP = f"""
CREATE EXTENSION IF NOT EXISTS vector;
ALTER TABLE occupations ADD COLUMN IF NOT EXISTS embedding vector({DIMENSIONS})
"""

SELECT = "SELECT soc_code, title, description, tasks FROM occupations"
UPDATE = "UPDATE occupations SET embedding = %s::vector WHERE soc_code = %s"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--all", action="store_true", help="re-embed every job")
    parser.add_argument(
        "--requests-per-minute",
        type=float,
        default=3,
        help="Voyage request budget (default: 3, the lowest tier)",
    )
    parser.add_argument(
        "--tokens-per-minute",
        type=float,
        default=10_000,
        help="Voyage token budget (default: 10000, the lowest tier)",
    )
    args = parser.parse_args(argv)

    database_url = os.environ.get("DATABASE_URL")
    if not database_url or not os.environ.get("VOYAGE_API_KEY"):
        print("DATABASE_URL and VOYAGE_API_KEY must be set.", file=sys.stderr)
        return 1

    import psycopg

    with psycopg.connect(database_url) as conn:
        with conn.cursor() as cur:
            cur.execute(SETUP)
            cur.execute(SELECT if args.all else SELECT + " WHERE embedding IS NULL")
            rows = cur.fetchall()
        conn.commit()
        done = embed_rows(conn, rows, args.requests_per_minute, args.tokens_per_minute)
    if done == len(rows):
        print(f"Done: {done} occupations embedded.")
        return 0
    return 1


def embed_rows(
    conn,
    rows: list[tuple],
    requests_per_minute: float | None = None,
    tokens_per_minute: float | None = None,
) -> int:
    """Embed (soc_code, title, description, tasks) rows, committing each batch.
    Returns how many were saved; stops early, keeping what is saved, if
    Voyage keeps failing."""
    texts = [job_text(title, desc, list(tasks)) for _, title, desc, tasks in rows]
    done = 0
    try:
        for start, vectors in embed_batches(
            texts,
            "document",
            requests_per_minute=requests_per_minute,
            tokens_per_minute=tokens_per_minute,
        ):
            with conn.cursor() as cur:
                cur.executemany(
                    UPDATE,
                    [
                        (to_pgvector(v), rows[start + i][0])
                        for i, v in enumerate(vectors)
                    ],
                )
            conn.commit()
            done += len(vectors)
            print(f"Embedded {done} of {len(rows)} occupations.")
    except EmbeddingError as error:
        print(f"Stopped: {error}. Run again to resume.", file=sys.stderr)
    return done


if __name__ == "__main__":
    raise SystemExit(main())
