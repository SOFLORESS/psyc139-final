"""Hidden gems: strong fits that few people work in.

A second view of the same model. The student's matches are ranked exactly
as on the main results page (same fit scores, deal-breakers and salary
floor). Among the best-fitting `pool` jobs, the ones with the fewest US
workers come first, so students see good fits they may never have heard of.

Employment is BLS OEWS national employment, stored with each job's wages.
Jobs without their own employment count are left out: those with none, and
those whose wages are for a broader BLS group, whose count would overstate
the job's size. Several O*NET jobs can share one BLS code and so one count.
"""

from collections.abc import Mapping

from src.matching import Match
from src.schema.profile import JobProfile

DEFAULT_POOL = 100


def employment(job: JobProfile) -> int | None:
    """The job's own US employment, or None if BLS has no count for it."""
    wages = job.profile.wages
    if wages is None or wages.broader_group:
        return None
    return wages.employment


def hidden_gems(
    matches: list[Match],
    jobs: Mapping[str, JobProfile],
    pool: int = DEFAULT_POOL,
    top_n: int = 20,
) -> list[Match]:
    """matches must be best first. Returns up to top_n of the best `pool`
    matches, fewest workers first (ties: better fit first)."""
    counted = [
        (employment(jobs[m.soc_code]), i, m)
        for i, m in enumerate(matches[:pool])
        if employment(jobs[m.soc_code]) is not None
    ]
    counted.sort(key=lambda t: (t[0], t[1]))
    return [m for _, _, m in counted[:top_n]]
