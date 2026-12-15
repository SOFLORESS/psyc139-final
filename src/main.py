"""The VICE API (see src/CONTRACT.md).

Stateless: nothing a student submits is stored. The browser keeps the
student's answers and profile and sends the profile back for matching and
explanations.

Jobs are read from Postgres (DATABASE_URL) on first use and kept in memory;
there are under a thousand. If the built React app exists in frontend/dist,
it is served at /.
"""

import logging
import os
import threading
from collections.abc import Callable
from pathlib import Path
from typing import Annotated, Any

from fastapi import Depends, FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from src.assessment.build import AssessmentAnswers, ProfileDraft, build_profile
from src.assessment.questions import (
    INTEREST_ITEMS,
    OPEN_PROMPTS,
    PROMPTS_FOR_SCALE,
    SALARY_PROMPT,
    SCALES,
    SECTION_TITLES,
    WORK_STYLE_ITEMS,
    WORK_VALUE_ITEMS,
    Construct,
    OpenPrompt,
)
from src.associations import Associations, suggest_associations
from src.explain import Explanation, ExplanationError, explain_match
from src.gems import DEFAULT_POOL, employment, hidden_gems
from src.matching import Match, load_jobs, rank
from src.outreach import MAX_SCHOOL, Outreach, draft_outreach
from src.places import Places, find_places
from src.schema.profile import JobProfile, Skill, WorkContext
from src.schema.student import StudentProfile

FRONTEND = Path(__file__).resolve().parent.parent / "frontend" / "dist"
MAX_TOP_N = 100

log = logging.getLogger("vice")

app = FastAPI(title="VICE", version="1.0")


# --- dependencies (overridden in tests) ---


class JobStore:
    """Every job, its embedding (if any), and a lookup by SOC code."""

    def __init__(self, jobs: list[JobProfile], embeddings: dict[str, list[float]]):
        self.jobs = jobs
        self.embeddings = embeddings
        self.by_code = {job.soc_code: job for job in jobs}


_store: JobStore | None = None
_store_lock = threading.Lock()


def get_store() -> JobStore:
    global _store
    with _store_lock:
        if _store is None:
            url = os.environ.get("DATABASE_URL")
            if not url:
                raise HTTPException(503, "The job database is not configured.")
            import psycopg

            try:
                with psycopg.connect(url) as conn:
                    _store = JobStore(*load_jobs(conn))
            except psycopg.Error as error:
                raise HTTPException(
                    503, "The job database could not be reached."
                ) from error
        return _store


def get_claude():
    """An Anthropic client, or None when ANTHROPIC_API_KEY is not set."""
    if not os.environ.get("ANTHROPIC_API_KEY"):
        return None
    import anthropic

    return anthropic.Anthropic()


def get_embed_query() -> Callable[[str], list[float]] | None:
    """None means: embed with Voyage (VOYAGE_API_KEY)."""


Store = Annotated[JobStore, Depends(get_store)]
Claude = Annotated[Any, Depends(get_claude)]
EmbedQuery = Annotated[Any, Depends(get_embed_query)]


# --- response models ---


class ItemOut(BaseModel):
    id: str
    text: str


class Section(BaseModel):
    id: Construct
    title: str
    prompt: str
    scale: list[str]
    items: list[ItemOut]


class OpenPromptOut(BaseModel):
    id: OpenPrompt
    section: str
    text: str


class SalaryPrompt(BaseModel):
    section: str
    text: str


class Options(BaseModel):
    """What a student can add on the review page."""

    work_context: list[WorkContext]
    skills: list[Skill]


class Assessment(BaseModel):
    sections: list[Section]
    open_prompts: list[OpenPromptOut]
    salary_prompt: SalaryPrompt
    options: Options


class MatchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    profile: StudentProfile
    top_n: int = Field(default=20, ge=1, le=MAX_TOP_N)


class MatchOut(Match):
    description: str
    median_wage: float | None  # yearly, US dollars (BLS OEWS)
    hourly_median_wage: float | None
    employment: int | None  # US workers in this job (BLS OEWS)
    fit_rank: int  # 1 = the student's best fit among all jobs that passed


class Matches(BaseModel):
    matches: list[MatchOut]
    filtered_out: int
    total_jobs: int


class GemsRequest(MatchRequest):
    pool: int = Field(default=DEFAULT_POOL, ge=1, le=1000)


class ExplainRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    profile: StudentProfile
    soc_code: str


class JobRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    soc_code: str


class OutreachRequest(ExplainRequest):
    school: str | None = Field(default=None, max_length=MAX_SCHOOL)
    explanation: Explanation | None = None


# --- endpoints ---


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/assessment")
def assessment() -> Assessment:
    sections = [
        Section(
            id=construct,
            title=SECTION_TITLES[construct],
            prompt=PROMPTS_FOR_SCALE[construct],
            scale=SCALES[construct],
            items=[ItemOut(id=i.id, text=i.text) for i in items],
        )
        for construct, items in (
            (Construct.INTERESTS, INTEREST_ITEMS),
            (Construct.WORK_VALUES, WORK_VALUE_ITEMS),
            (Construct.WORK_STYLES, WORK_STYLE_ITEMS),
        )
    ]
    return Assessment(
        sections=sections,
        open_prompts=[
            OpenPromptOut(id=p, section=spec["section"], text=spec["text"])
            for p, spec in OPEN_PROMPTS.items()
        ],
        salary_prompt=SalaryPrompt(**SALARY_PROMPT),
        options=Options(work_context=list(WorkContext), skills=list(Skill)),
    )


@app.post("/api/profile")
def profile(
    answers: AssessmentAnswers, client: Claude, embed_query: EmbedQuery
) -> ProfileDraft:
    warnings = []
    if client is None and any(a.strip() for a in answers.open.values()):
        warnings.append(
            "Your written answers could not be scored because Claude is not "
            "set up on the server. Please set your priorities, workplace and "
            "skills on the review page."
        )
        answers = answers.model_copy(update={"open": {}})
    try:
        draft = build_profile(answers, client=client, embed_query=embed_query)
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    draft.warnings[:0] = warnings
    for warning in draft.warnings:
        log.warning("Profile built with a warning: %s", warning)
    return draft


def _match_out(match: Match, store: JobStore, fit_rank: int) -> MatchOut:
    job = store.by_code[match.soc_code]
    wages = job.profile.wages
    return MatchOut(
        **match.model_dump(),
        description=job.description,
        median_wage=wages.median if wages else None,
        hourly_median_wage=wages.hourly_median if wages else None,
        employment=employment(job),
        fit_rank=fit_rank,
    )


@app.post("/api/matches")
def matches(request: MatchRequest, store: Store) -> Matches:
    ranking = rank(request.profile, store.jobs, store.embeddings, request.top_n)
    return Matches(
        matches=[_match_out(m, store, i + 1) for i, m in enumerate(ranking.matches)],
        filtered_out=ranking.filtered_out,
        total_jobs=len(store.jobs),
    )


@app.post("/api/gems")
def gems(request: GemsRequest, store: Store) -> Matches:
    ranking = rank(request.profile, store.jobs, store.embeddings, request.pool)
    found = hidden_gems(ranking.matches, store.by_code, request.pool, request.top_n)
    ranks = {m.soc_code: i + 1 for i, m in enumerate(ranking.matches)}
    return Matches(
        matches=[_match_out(m, store, ranks[m.soc_code]) for m in found],
        filtered_out=ranking.filtered_out,
        total_jobs=len(store.jobs),
    )


def _match_for(request: ExplainRequest, store: JobStore) -> tuple[JobProfile, Match]:
    job = store.by_code.get(request.soc_code)
    if job is None:
        raise HTTPException(404, f"No job with SOC code {request.soc_code!r}.")
    # Rank every job: calling fit is rescaled across all of them.
    ranking = rank(request.profile, store.jobs, store.embeddings, top_n=None)
    match = next((m for m in ranking.matches if m.soc_code == job.soc_code), None)
    if match is None:
        raise HTTPException(
            404, "This job is filtered out by your deal-breakers or minimum salary."
        )
    return job, match


def _need_claude(client, what: str) -> None:
    if client is None:
        log.warning("%s refused: ANTHROPIC_API_KEY is not set", what)
        raise HTTPException(503, "Claude is not set up on the server.")


@app.post("/api/explanations")
def explanations(request: ExplainRequest, store: Store, client: Claude) -> Explanation:
    job, match = _match_for(request, store)
    _need_claude(client, "Explanation")
    try:
        return explain_match(request.profile, job, match, client)
    except ExplanationError as error:
        log.warning("Explanation failed for %s: %s", job.soc_code, error)
        raise HTTPException(502, str(error)) from error


@app.post("/api/outreach")
def outreach(request: OutreachRequest, store: Store, client: Claude) -> Outreach:
    if request.explanation and request.explanation.soc_code != request.soc_code:
        raise HTTPException(422, "The explanation is for a different job.")
    job, match = _match_for(request, store)
    _need_claude(client, "Outreach draft")
    school = (request.school or "").strip() or None
    try:
        return draft_outreach(
            request.profile, job, match, school, request.explanation, client
        )
    except ExplanationError as error:
        log.warning("Outreach draft failed for %s: %s", job.soc_code, error)
        raise HTTPException(502, str(error)) from error


@app.post("/api/associations")
def associations(request: JobRequest, store: Store, client: Claude) -> Associations:
    job = store.by_code.get(request.soc_code)
    if job is None:
        raise HTTPException(404, f"No job with SOC code {request.soc_code!r}.")
    _need_claude(client, "Association suggestions")
    try:
        return suggest_associations(job, client)
    except ExplanationError as error:
        log.warning("Association suggestions failed for %s: %s", job.soc_code, error)
        raise HTTPException(502, str(error)) from error


@app.post("/api/places")
def places(request: JobRequest, store: Store, client: Claude) -> Places:
    job = store.by_code.get(request.soc_code)
    if job is None:
        raise HTTPException(404, f"No job with SOC code {request.soc_code!r}.")
    _need_claude(client, "Place search")
    try:
        return find_places(job, client)
    except ExplanationError as error:
        log.warning("Place search failed for %s: %s", job.soc_code, error)
        raise HTTPException(502, str(error)) from error


if FRONTEND.is_dir():
    app.mount("/", StaticFiles(directory=FRONTEND, html=True), name="frontend")
