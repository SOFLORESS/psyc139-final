"""One-time import of O*NET occupations into Postgres, in the shared profile schema.

Run from the project root:

    python -m scripts.import_onet           # downloads both O*NET releases
    python -m scripts.import_onet \\
        --source DIR --values-source DIR    # uses unzipped copies instead

Two O*NET releases are combined:

* 31.0 (CSV): occupations, interests and work styles.
* 30.2 (text): work values. O*NET dropped Work Values in 30.3, so 30.2 is the
  last release that has them.

Occupations need interests and work styles to be imported. Work values are
optional, since 30.2 has none for some newer occupations.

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
    ONET_WORK_VALUE_NAMES,
    Interests,
    JobProfile,
    JobTraits,
    WorkStyles,
    WorkValues,
    normalize_onet,
)

ONET_URL = "https://www.onetcenter.org/dl_files/database/db_{version}_{fmt}.zip"

MAIN_VERSION = "31_0"  # CSV release: occupations, interests, work styles
VALUES_VERSION = "30_2"  # text release: the last one with Work Values

OCCUPATIONS_FILE = "occupation_data.csv"
INTERESTS_FILE = "career_interest_types.csv"
WORK_STYLES_FILE = "work_styles.csv"
WORK_VALUES_FILE = "Work Values.txt"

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


def read_rows(text: str, delimiter: str = ",") -> list[dict[str, str]]:
    """Parse one O*NET file with a header row (CSV, or tab-delimited text)."""
    return list(csv.DictReader(io.StringIO(text), delimiter=delimiter))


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
    occupations: str, interests: str, work_styles: str, work_values: str
) -> tuple[list[JobProfile], int]:
    """Build validated job profiles. Returns the jobs and how many were skipped.

    occupations, interests and work_styles are CSV (31.0); work_values is
    tab-delimited text (30.2).
    """
    interest_scores = collect_scores(read_rows(interests), "OI", ONET_INTEREST_NAMES)
    style_scores = collect_scores(read_rows(work_styles), "WI", ONET_WORK_STYLE_NAMES)
    value_scores = collect_scores(
        read_rows(work_values, delimiter="\t"), "EX", ONET_WORK_VALUE_NAMES
    )

    def complete(scores: dict[str, float] | None, names: dict) -> bool:
        return scores is not None and len(scores) == len(names)

    jobs, skipped = [], 0
    for row in read_rows(occupations):
        code = row["O*NET-SOC Code"]
        i = interest_scores.get(code)
        v = value_scores.get(code)
        w = style_scores.get(code)
        # Some occupations lack interest or style data; skip those.
        if not (
            complete(i, ONET_INTEREST_NAMES) and complete(w, ONET_WORK_STYLE_NAMES)
        ):
            skipped += 1
            continue
        jobs.append(
            JobProfile(
                soc_code=code,
                title=row["Title"],
                description=row.get("Description", ""),
                profile=JobTraits(
                    interests=Interests(**i),
                    work_values=(
                        WorkValues(**v) if complete(v, ONET_WORK_VALUE_NAMES) else None
                    ),
                    work_styles=WorkStyles(**w),
                ),
            )
        )
    return jobs, skipped


def load_files(
    source: Path | None, version: str, fmt: str, names: Iterable[str]
) -> dict[str, str]:
    """Read files from an unzipped release, or download the release zip."""
    if source is not None:
        return {n: (source / n).read_text(encoding="utf-8") for n in names}

    url = ONET_URL.format(version=version, fmt=fmt)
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
        "--source", type=Path, help=f"unzipped db_{MAIN_VERSION}_csv directory"
    )
    parser.add_argument(
        "--values-source",
        type=Path,
        help=f"unzipped db_{VALUES_VERSION}_text directory (for Work Values)",
    )
    args = parser.parse_args(argv)

    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        print("DATABASE_URL is not set.", file=sys.stderr)
        return 1

    main_files = load_files(
        args.source,
        MAIN_VERSION,
        "csv",
        (OCCUPATIONS_FILE, INTERESTS_FILE, WORK_STYLES_FILE),
    )
    value_files = load_files(
        args.values_source, VALUES_VERSION, "text", (WORK_VALUES_FILE,)
    )
    jobs, skipped = build_jobs(
        main_files[OCCUPATIONS_FILE],
        main_files[INTERESTS_FILE],
        main_files[WORK_STYLES_FILE],
        value_files[WORK_VALUES_FILE],
    )
    save(jobs, database_url)
    no_values = sum(j.profile.work_values is None for j in jobs)
    print(
        f"Imported {len(jobs)} occupations ({no_values} without work values; "
        f"{skipped} skipped: missing O*NET data)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
