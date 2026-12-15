"""One-time import of O*NET occupations into Postgres, in the shared profile schema.

Run from the project root:

    python -m scripts.import_onet                  # downloads the O*NET text database
    python -m scripts.import_onet --source DIR     # uses an unzipped copy (db_31_0_csv/)

It reads the CSV release (O*NET 31.0 or later), where Work Values were
replaced by Work Styles.

The database is chosen only by DATABASE_URL. The import is idempotent: it
creates the table if needed and upserts by SOC code; it never deletes rows.
"""

import argparse
import csv
import io
import os
import sys
import urllib.request
import zipfile
from collections import defaultdict
from collections.abc import Iterable
from pathlib import Path

from src.schema.profile import (
    ONET_INTEREST_NAMES,
    ONET_WORK_STYLE_NAMES,
    Interests,
    JobProfile,
    Profile,
    WorkStyles,
    normalize_onet,
)

ONET_VERSION = "31_0"
ONET_URL = "https://www.onetcenter.org/dl_files/database/db_{version}_csv.zip"

OCCUPATIONS_FILE = "occupation_data.csv"
INTERESTS_FILE = "career_interest_types.csv"
WORK_STYLES_FILE = "work_styles.csv"

CREATE_TABLE = """
CREATE TABLE IF NOT EXISTS occupations (
    soc_code    TEXT PRIMARY KEY,
    title       TEXT NOT NULL,
    description TEXT NOT NULL,
    profile     JSONB NOT NULL
)
"""

UPSERT = """
INSERT INTO occupations (soc_code, title, description, profile)
VALUES (%s, %s, %s, %s)
ON CONFLICT (soc_code) DO UPDATE
SET title = EXCLUDED.title,
    description = EXCLUDED.description,
    profile = EXCLUDED.profile
"""


def read_rows(text: str) -> list[dict[str, str]]:
    """Parse one O*NET CSV file (with a header row)."""
    return list(csv.DictReader(io.StringIO(text)))


def collect_scores(
    rows: Iterable[dict[str, str]], scale_id: str, names: dict
) -> dict[str, dict[str, float]]:
    """Pick one scale's scores per occupation, keyed by our dimension names."""
    scores: dict[str, dict[str, float]] = defaultdict(dict)
    for row in rows:
        if row["Scale ID"] != scale_id:
            continue
        dim = names.get(row["Element Name"])
        if dim is None:
            continue
        scores[row["O*NET-SOC Code"]][dim.value] = normalize_onet(
            float(row["Data Value"]), scale_id
        )
    return scores


def build_jobs(
    occupations: str, interests: str, work_styles: str
) -> tuple[list[JobProfile], int]:
    """Build validated job profiles. Returns the jobs and how many were skipped."""
    interest_scores = collect_scores(read_rows(interests), "OI", ONET_INTEREST_NAMES)
    style_scores = collect_scores(read_rows(work_styles), "WI", ONET_WORK_STYLE_NAMES)

    jobs, skipped = [], 0
    for row in read_rows(occupations):
        code = row["O*NET-SOC Code"]
        i, w = interest_scores.get(code), style_scores.get(code)
        # O*NET has no interest or work style data for some occupations; skip those.
        if (
            not i
            or not w
            or len(i) < len(ONET_INTEREST_NAMES)
            or len(w) < len(ONET_WORK_STYLE_NAMES)
        ):
            skipped += 1
            continue
        jobs.append(
            JobProfile(
                soc_code=code,
                title=row["Title"],
                description=row.get("Description", ""),
                profile=Profile(interests=Interests(**i), work_styles=WorkStyles(**w)),
            )
        )
    return jobs, skipped


def load_source(source: Path | None, version: str) -> dict[str, str]:
    names = (OCCUPATIONS_FILE, INTERESTS_FILE, WORK_STYLES_FILE)
    if source is not None:
        return {n: (source / n).read_text(encoding="utf-8") for n in names}

    url = ONET_URL.format(version=version)
    print(f"Downloading {url}")
    with urllib.request.urlopen(url) as resp:
        archive = zipfile.ZipFile(io.BytesIO(resp.read()))
    by_name = {Path(m).name: m for m in archive.namelist()}
    return {n: archive.read(by_name[n]).decode("utf-8") for n in names}


def save(jobs: list[JobProfile], database_url: str) -> None:
    import psycopg

    with psycopg.connect(database_url) as conn, conn.cursor() as cur:
        cur.execute(CREATE_TABLE)
        cur.executemany(
            UPSERT,
            [
                (j.soc_code, j.title, j.description, j.profile.model_dump_json())
                for j in jobs
            ],
        )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--source", type=Path, help="directory of unzipped O*NET text files"
    )
    parser.add_argument(
        "--version", default=ONET_VERSION, help="O*NET release, e.g. 31_0"
    )
    args = parser.parse_args(argv)

    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        print("DATABASE_URL is not set.", file=sys.stderr)
        return 1

    files = load_source(args.source, args.version)
    jobs, skipped = build_jobs(
        files[OCCUPATIONS_FILE], files[INTERESTS_FILE], files[WORK_STYLES_FILE]
    )
    save(jobs, database_url)
    print(f"Imported {len(jobs)} occupations ({skipped} skipped: missing O*NET data).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
