"""One-time import of O*NET occupations into Postgres, in the shared profile schema.

Run from the project root:

    python -m scripts.import_onet           # downloads both O*NET releases
    python -m scripts.import_onet \\
        --source DIR --values-source DIR    # uses unzipped copies instead

Two O*NET releases are combined:

* 31.0 (CSV): occupations, interests, work styles, work context, skills and
  task statements.
* 30.2 (text): work values. O*NET dropped Work Values in 30.3, so 30.2 is the
  last release that has them.

Wages are optional and come from BLS, not O*NET: pass the yearly OEWS
national file with --wages (see scripts.oews). Without it, wages already
stored are kept.

Occupations need interests and work styles to be imported. Work values,
work context and skills are optional, since O*NET has none for some
occupations. A job without work values gets the average values of its
most related occupations (O*NET "Related Occupations", Primary tiers) that
have them, recorded in work_values_estimated_from. Task text is stored for embedding (see scripts.embed_jobs).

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

from scripts.oews import collect_wages, load_oews, wages_for
from src.schema.profile import (
    ONET_INTEREST_NAMES,
    ONET_SKILL_NAMES,
    ONET_WORK_CONTEXT_NAMES,
    ONET_WORK_STYLE_NAMES,
    ONET_WORK_VALUE_NAMES,
    Interests,
    JobProfile,
    JobTraits,
    RelatedJob,
    Skills,
    Wages,
    WorkContextScores,
    WorkStyles,
    WorkValues,
    normalize_onet,
)

ONET_URL = "https://www.onetcenter.org/dl_files/database/db_{version}_{fmt}.zip"

MAIN_VERSION = "31_0"  # CSV release: everything except work values
VALUES_VERSION = "30_2"  # text release: the last one with Work Values

OCCUPATIONS_FILE = "occupation_data.csv"
INTERESTS_FILE = "career_interest_types.csv"
WORK_STYLES_FILE = "work_styles.csv"
WORK_CONTEXT_FILE = "work_context.csv"
SKILLS_FILES = ("essential_skills.csv", "transferable_skills.csv")
TASKS_FILE = "task_statements.csv"
RELATED_FILE = "related_occupations.csv"

ESTIMATE_FROM = 3  # related occupations averaged to estimate missing work values
WORK_VALUES_FILE = "Work Values.txt"

CREATE_TABLE = """
CREATE TABLE IF NOT EXISTS occupations (
    soc_code    TEXT PRIMARY KEY,
    title       TEXT NOT NULL,
    description TEXT NOT NULL,
    profile     JSONB NOT NULL
);
ALTER TABLE occupations ADD COLUMN IF NOT EXISTS tasks TEXT[] NOT NULL DEFAULT '{}'
"""

UPSERT = """
INSERT INTO occupations (soc_code, title, description, profile, tasks)
VALUES (%s, %s, %s, %s, %s)
ON CONFLICT (soc_code) DO UPDATE
SET title = EXCLUDED.title,
    description = EXCLUDED.description,
    profile = EXCLUDED.profile,
    tasks = EXCLUDED.tasks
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


def collect_tasks(rows: Iterable[dict[str, str]]) -> dict[str, list[str]]:
    """Each occupation's task statements: its Core tasks, or all of its tasks
    when O*NET marks none as Core."""
    core: dict[str, list[str]] = defaultdict(list)
    every: dict[str, list[str]] = defaultdict(list)
    for row in rows:
        code, task = row["O*NET-SOC Code"], row["Task"].strip()
        if not task:
            continue
        every[code].append(task)
        if row.get("Task Type") == "Core":
            core[code].append(task)
    return {code: core.get(code) or tasks for code, tasks in every.items()}


def related_occupations(rows: Iterable[dict[str, str]]) -> dict[str, list[str]]:
    """Each occupation's Primary related occupations, most related first.
    Supplemental ones are left out as too loosely related to borrow from."""
    ranked: dict[str, list[tuple[int, int, str]]] = defaultdict(list)
    for row in rows:
        tier = row["Relatedness Tier"]
        if tier not in ("Primary-Short", "Primary-Long"):
            continue
        ranked[row["O*NET-SOC Code"]].append(
            (tier != "Primary-Short", int(row["Index"]), row["Related O*NET-SOC Code"])
        )
    return {code: [c for *_, c in sorted(items)] for code, items in ranked.items()}


def estimate_work_values(
    jobs: list[JobProfile], related: dict[str, list[str]]
) -> list[JobProfile]:
    """Fill in missing work values from related jobs with measured values.

    Averages up to ESTIMATE_FROM related occupations, most related first.
    Only measured values are borrowed, never other estimates.
    """
    measured = {j.soc_code: j for j in jobs if j.profile.work_values is not None}
    out = []
    for job in jobs:
        sources = [measured[c] for c in related.get(job.soc_code, []) if c in measured][
            :ESTIMATE_FROM
        ]
        if job.profile.work_values is not None or not sources:
            out.append(job)
            continue
        mean = {
            dim: sum(getattr(s.profile.work_values, dim) for s in sources)
            / len(sources)
            for dim in WorkValues.model_fields
        }
        traits = JobTraits.model_validate(
            {
                **job.profile.model_dump(),
                "work_values": WorkValues(**mean).model_dump(),
                "work_values_estimated_from": [
                    RelatedJob(soc_code=s.soc_code, title=s.title).model_dump()
                    for s in sources
                ],
            }
        )
        out.append(job.model_copy(update={"profile": traits}))
    return out


def build_jobs(
    occupations: str,
    interests: str,
    work_styles: str,
    work_values: str,
    work_context: str = "",
    skills: Iterable[str] = (),
    tasks: str = "",
    related: str = "",
) -> tuple[list[JobProfile], int]:
    """Build validated job profiles. Returns the jobs and how many were skipped.

    work_values is tab-delimited text (30.2); every other file is CSV (31.0).
    skills is the text of each skills file (essential and transferable).
    """
    interest_scores = collect_scores(read_rows(interests), "OI", ONET_INTEREST_NAMES)
    style_scores = collect_scores(read_rows(work_styles), "WI", ONET_WORK_STYLE_NAMES)
    value_scores = collect_scores(
        read_rows(work_values, delimiter="\t"), "EX", ONET_WORK_VALUE_NAMES
    )
    context_rows = read_rows(work_context) if work_context else []
    context_scores = collect_scores(context_rows, "CX", ONET_WORK_CONTEXT_NAMES)
    # The work week is the one item rated on scale CT instead of CX.
    for code, week in collect_scores(
        context_rows, "CT", ONET_WORK_CONTEXT_NAMES
    ).items():
        context_scores[code].update(week)
    skill_scores: dict[str, dict[str, float]] = defaultdict(dict)
    for text in skills:
        for code, scores in collect_scores(
            read_rows(text), "IM", ONET_SKILL_NAMES
        ).items():
            skill_scores[code].update(scores)
    task_text = collect_tasks(read_rows(tasks)) if tasks else {}

    def complete(scores: dict[str, float] | None, names: dict) -> bool:
        return scores is not None and len(scores) == len(names)

    jobs, skipped = [], 0
    for row in read_rows(occupations):
        code = row["O*NET-SOC Code"]
        i = interest_scores.get(code)
        v = value_scores.get(code)
        w = style_scores.get(code)
        c = context_scores.get(code)
        s = skill_scores.get(code)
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
                tasks=task_text.get(code, []),
                profile=JobTraits(
                    interests=Interests(**i),
                    work_values=(
                        WorkValues(**v) if complete(v, ONET_WORK_VALUE_NAMES) else None
                    ),
                    work_styles=WorkStyles(**w),
                    work_context=(
                        WorkContextScores(**c)
                        if complete(c, ONET_WORK_CONTEXT_NAMES)
                        else None
                    ),
                    skills=Skills(**s) if complete(s, ONET_SKILL_NAMES) else None,
                ),
            )
        )
    if related:
        jobs = estimate_work_values(jobs, related_occupations(read_rows(related)))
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
                (
                    j.soc_code,
                    j.title,
                    j.description,
                    j.profile.model_dump_json(),
                    j.tasks,
                )
                for j in jobs
            ],
        )


def attach_wages(jobs: list[JobProfile], wages: dict[str, Wages]) -> list[JobProfile]:
    """Give each job the BLS wages for its SOC code (see scripts.oews)."""
    out = []
    for job in jobs:
        traits = job.profile.model_copy(
            update={"wages": wages_for(job.soc_code, wages)}
        )
        out.append(job.model_copy(update={"profile": traits}))
    return out


def keep_stored_wages(jobs: list[JobProfile], database_url: str) -> list[JobProfile]:
    """Copy wages already in the database onto jobs imported without --wages."""
    import psycopg

    with psycopg.connect(database_url) as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT to_regclass('occupations') IS NOT NULL",
        )
        if not cur.fetchone()[0]:
            return jobs
        cur.execute(
            "SELECT soc_code, profile->'wages' FROM occupations "
            "WHERE profile->'wages' IS NOT NULL AND profile->'wages' != 'null'"
        )
        stored = {code: Wages.model_validate(w) for code, w in cur.fetchall()}
    return [
        j.model_copy(
            update={
                "profile": j.profile.model_copy(update={"wages": stored[j.soc_code]})
            }
        )
        if j.soc_code in stored
        else j
        for j in jobs
    ]


def summary(jobs: list[JobProfile], skipped: int) -> str:
    """One line saying how many jobs imported, and which optional data they lack."""
    estimated = sum(bool(j.profile.work_values_estimated_from) for j in jobs)
    missing = {
        "work values": sum(j.profile.work_values is None for j in jobs),
        "work context": sum(j.profile.work_context is None for j in jobs),
        "skills": sum(j.profile.skills is None for j in jobs),
        "tasks": sum(not j.tasks for j in jobs),
        "yearly wages": sum(
            j.profile.wages is None or j.profile.wages.median is None for j in jobs
        ),
    }
    lacking = ", ".join(f"{n} without {what}" for what, n in missing.items())
    return (
        f"Imported {len(jobs)} occupations ({estimated} with estimated work "
        f"values; {lacking}; "
        f"{skipped} skipped: missing O*NET data)."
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
    parser.add_argument(
        "--wages",
        type=Path,
        help="BLS OEWS national file (national_M<year>_dl.xlsx, or its .zip)",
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
        (
            OCCUPATIONS_FILE,
            INTERESTS_FILE,
            WORK_STYLES_FILE,
            WORK_CONTEXT_FILE,
            *SKILLS_FILES,
            TASKS_FILE,
            RELATED_FILE,
        ),
    )
    value_files = load_files(
        args.values_source, VALUES_VERSION, "text", (WORK_VALUES_FILE,)
    )
    jobs, skipped = build_jobs(
        main_files[OCCUPATIONS_FILE],
        main_files[INTERESTS_FILE],
        main_files[WORK_STYLES_FILE],
        value_files[WORK_VALUES_FILE],
        work_context=main_files[WORK_CONTEXT_FILE],
        skills=[main_files[f] for f in SKILLS_FILES],
        tasks=main_files[TASKS_FILE],
        related=main_files[RELATED_FILE],
    )
    if args.wages:
        rows, year = load_oews(args.wages)
        jobs = attach_wages(jobs, collect_wages(rows, year))
    else:
        jobs = keep_stored_wages(jobs, database_url)
    save(jobs, database_url)
    print(summary(jobs, skipped))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
