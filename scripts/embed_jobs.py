"""Embed every imported occupation for calling fit, with Voyage AI.

Run from the project root, after scripts.import_onet:

    python -m scripts.embed_jobs          # only jobs without an embedding
    python -m scripts.embed_jobs --all    # re-embed every job

Needs DATABASE_URL and VOYAGE_API_KEY. Adds the pgvector extension and an
`embedding` column to `occupations` if they are missing; never deletes rows.
"""

import argparse
import os
import sys

from src.embeddings import DIMENSIONS, embed, to_pgvector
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
    args = parser.parse_args(argv)

    database_url = os.environ.get("DATABASE_URL")
    if not database_url or not os.environ.get("VOYAGE_API_KEY"):
        print("DATABASE_URL and VOYAGE_API_KEY must be set.", file=sys.stderr)
        return 1

    import psycopg

    with psycopg.connect(database_url) as conn, conn.cursor() as cur:
        cur.execute(SETUP)
        cur.execute(SELECT if args.all else SELECT + " WHERE embedding IS NULL")
        rows = cur.fetchall()
        texts = [job_text(title, desc, list(tasks)) for _, title, desc, tasks in rows]
        vectors = embed(texts, "document")
        cur.executemany(
            UPDATE, [(to_pgvector(v), row[0]) for v, row in zip(vectors, rows)]
        )
    print(f"Embedded {len(rows)} occupations.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
