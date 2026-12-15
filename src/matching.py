"""Rank jobs for a student.

Each job gets a score from 0 to 1 per term of person-job fit:

* interests, work values, work styles: profile correspondence, the Pearson
  correlation between the student's and the job's scores, mapped from
  -1..1 to 0..1. Correlation compares the shape of two profiles (which
  dimensions are high, which low), as in Holland congruence and the Theory
  of Work Adjustment, and so is not thrown off by a student rating
  everything higher or lower than O*NET does.
* environment: 1 minus the mean distance between the work context levels
  the student wants and the job's, over the items the student spoke to.
* skills: 1 minus the mean shortfall, over the skills the student named, of
  the student's level below how important the skill is to the job. Being
  stronger than the job needs is not penalized: in the Theory of Work
  Adjustment's abilities-requirements fit, only a shortfall hurts.
* calling: cosine similarity between the student's calling embedding and the
  job's, rescaled across the jobs being ranked so the closest is 1 and the
  farthest 0 (raw embedding similarities sit in a narrow band).

The match score is the weighted mean of the terms that can be scored. A term
the job or the student has no data for is left out and its weight is spread
over the rest, never counted as 0. Each match carries plain-text notes on
what was missing or estimated.

Jobs that cross one of the student's deal-breakers, or whose median yearly
wage (BLS) is below the student's minimum salary, are filtered out first.
A job with no data to check against is kept with a note.
"""

import math
from collections.abc import Iterable, Mapping, Sequence

from pydantic import BaseModel, ConfigDict, Field

from src.schema.profile import JobProfile
from src.schema.student import StudentProfile, Term


class Match(BaseModel):
    """One ranked job, with the score behind it."""

    model_config = ConfigDict(extra="forbid")

    soc_code: str
    title: str
    score: float = Field(ge=0.0, le=1.0)
    terms: dict[Term, float | None]  # None: not scored for this job
    notes: list[str] = []


class Ranking(BaseModel):
    model_config = ConfigDict(extra="forbid")

    matches: list[Match]
    filtered_out: int  # jobs removed by a deal-breaker or the salary floor


def correlation(a: Sequence[float], b: Sequence[float]) -> float | None:
    """Pearson correlation, or None if either side is flat."""
    n = len(a)
    mean_a, mean_b = sum(a) / n, sum(b) / n
    da = [x - mean_a for x in a]
    db = [y - mean_b for y in b]
    norm = math.sqrt(sum(x * x for x in da) * sum(y * y for y in db))
    if norm == 0:
        return None
    return sum(x * y for x, y in zip(da, db)) / norm


def profile_fit(student: BaseModel, job: BaseModel) -> float:
    """Correspondence of two score models with the same fields, 0..1."""
    names = type(student).model_fields
    a = [getattr(student, n) for n in names]
    b = [getattr(job, n) for n in names]
    r = correlation(a, b)
    if r is None:  # a flat profile has no shape; compare levels instead
        return 1.0 - sum(abs(x - y) for x, y in zip(a, b)) / len(a)
    return (r + 1.0) / 2.0


def level_fit(wanted: Mapping[str, float], job: BaseModel) -> float:
    """1 minus the mean distance on the dimensions the student gave."""
    return 1.0 - sum(abs(v - getattr(job, k)) for k, v in wanted.items()) / len(wanted)


def shortfall_fit(levels: Mapping[str, float], job: BaseModel) -> float:
    """1 minus the mean amount the job needs beyond the student's level."""
    return 1.0 - sum(max(0.0, getattr(job, k) - v) for k, v in levels.items()) / len(
        levels
    )


def cosine(a: Sequence[float], b: Sequence[float]) -> float:
    norm = math.sqrt(sum(x * x for x in a) * sum(y * y for y in b))
    return sum(x * y for x, y in zip(a, b)) / norm if norm else 0.0


def deal_breaker_check(student: StudentProfile, job: JobProfile) -> bool | None:
    """True if the job passes every deal-breaker, False if it fails one,
    None if it has no work context data to check."""
    if not student.deal_breakers:
        return True
    context = job.profile.work_context
    if context is None:
        return None
    return all(
        limit.allows(getattr(context, limit.dimension))
        for limit in student.deal_breakers
    )


def salary_check(student: StudentProfile, job: JobProfile) -> bool | None:
    """True if the job's median yearly wage meets the student's minimum,
    False if below, None if the job has no yearly wage data."""
    if student.min_salary is None:
        return True
    wages = job.profile.wages
    if wages is None or wages.median is None:
        return None
    return wages.median >= student.min_salary


def term_scores(
    student: StudentProfile, job: JobProfile, calling: float | None
) -> dict[Term, float | None]:
    traits = job.profile
    return {
        Term.INTERESTS: profile_fit(student.interests, traits.interests),
        Term.WORK_VALUES: (
            profile_fit(student.work_values, traits.work_values)
            if traits.work_values is not None
            else None
        ),
        Term.WORK_STYLES: profile_fit(student.work_styles, traits.work_styles),
        Term.ENVIRONMENT: (
            level_fit(student.work_context, traits.work_context)
            if student.work_context and traits.work_context is not None
            else None
        ),
        Term.SKILLS: (
            shortfall_fit(student.skills, traits.skills)
            if student.skills and traits.skills is not None
            else None
        ),
        Term.CALLING: calling,
    }


def combine(terms: Mapping[Term, float | None], weights: Mapping[Term, float]) -> float:
    """Weighted mean over the terms that were scored and have weight."""
    used = {t: s for t, s in terms.items() if s is not None and weights.get(t, 0) > 0}
    total = sum(weights[t] for t in used)
    if total == 0:
        return 0.0
    return min(1.0, max(0.0, sum(weights[t] * s for t, s in used.items()) / total))


def calling_scores(
    student: StudentProfile,
    jobs: Iterable[JobProfile],
    embeddings: Mapping[str, Sequence[float]],
) -> dict[str, float]:
    """Calling fit per job, rescaled to 0..1 across the jobs with embeddings."""
    if student.calling_embedding is None:
        return {}
    raw = {
        j.soc_code: cosine(student.calling_embedding, embeddings[j.soc_code])
        for j in jobs
        if embeddings.get(j.soc_code) is not None
    }
    if not raw:
        return {}
    low, high = min(raw.values()), max(raw.values())
    if high == low:
        return {code: 1.0 for code in raw}
    return {code: (s - low) / (high - low) for code, s in raw.items()}


def notes_for(
    student: StudentProfile,
    job: JobProfile,
    terms: Mapping[Term, float | None],
    checked: bool | None,
    salary: bool | None = True,
) -> list[str]:
    notes = list(job.data_notes())
    if salary is None:
        notes.append(
            "This job has no yearly wage data, so your minimum salary could "
            "not be checked."
        )
    if student.calling_embedding is not None and terms[Term.CALLING] is None:
        notes.append("This job has no embedding yet, so calling fit is not scored.")
    if checked is None:
        notes.append(
            "This job has no work environment data, so your deal-breakers "
            "could not be checked."
        )
    return notes


def rank(
    student: StudentProfile,
    jobs: Iterable[JobProfile],
    embeddings: Mapping[str, Sequence[float]] | None = None,
    top_n: int | None = 20,
) -> Ranking:
    """Rank jobs for a student, best first. embeddings maps SOC code to the
    job's task embedding; jobs without one are scored without calling fit."""
    jobs = list(jobs)
    passed, filtered_out = [], 0
    for job in jobs:
        checked = deal_breaker_check(student, job)
        salary = salary_check(student, job)
        if checked is False or salary is False:
            filtered_out += 1
        else:
            passed.append((job, checked, salary))

    calling = calling_scores(student, [j for j, *_ in passed], embeddings or {})
    matches = []
    for job, checked, salary in passed:
        terms = term_scores(student, job, calling.get(job.soc_code))
        matches.append(
            Match(
                soc_code=job.soc_code,
                title=job.title,
                score=combine(terms, student.weights),
                terms=terms,
                notes=notes_for(student, job, terms, checked, salary),
            )
        )
    matches.sort(key=lambda m: (-m.score, m.title))
    return Ranking(
        matches=matches if top_n is None else matches[:top_n],
        filtered_out=filtered_out,
    )


def load_jobs(conn) -> tuple[list[JobProfile], dict[str, list[float]]]:
    """Read every job and its embedding (if any) from Postgres."""
    jobs, embeddings = [], {}
    with conn.cursor() as cur:
        cur.execute(
            "SELECT soc_code, title, description, tasks, profile, embedding::text "
            "FROM occupations"
        )
        for code, title, description, tasks, profile, embedding in cur.fetchall():
            jobs.append(
                JobProfile.model_validate(
                    {
                        "soc_code": code,
                        "title": title,
                        "description": description,
                        "tasks": list(tasks),
                        "profile": profile,
                    }
                )
            )
            if embedding is not None:
                embeddings[code] = [float(x) for x in embedding.strip("[]").split(",")]
    return jobs, embeddings
