"""Turn a student's assessment answers into a StudentProfile draft.

* Likert answers give interests, work values and work styles.
* Claude scores the open-ended answers into weights, work context
  preferences, deal-breakers and skills (src.scoring), each with a quote.
* The calling answer is embedded with Voyage for calling fit.
* The salary answer is a number and needs no AI.

The result is a draft: the app shows it to the student, with the evidence
behind each AI-extracted item, and lets them correct it before matching. If
Claude or Voyage fails, the draft is still built without that part and a
warning says what is missing, so the student can fill it in by hand.
"""

from collections.abc import Callable

from pydantic import BaseModel, ConfigDict, Field

from src.assessment.questions import Construct, OpenPrompt, score_likert
from src.embeddings import EmbeddingError, embed
from src.schema.student import DEFAULT_WEIGHTS, StudentProfile
from src.scoring import OpenScores, ScoringError, score_open_answers


class AssessmentAnswers(BaseModel):
    """Everything a student submits."""

    model_config = ConfigDict(extra="forbid")

    likert: dict[str, int]
    open: dict[OpenPrompt, str] = Field(default_factory=dict)
    min_salary: float | None = Field(default=None, ge=0)


class Evidence(BaseModel):
    """Why an AI-extracted value is in the profile, for the review screen."""

    model_config = ConfigDict(extra="forbid")

    field: str  # e.g. "weights.calling", "work_context.teamwork"
    value: float | str
    quote: str


class ProfileDraft(BaseModel):
    model_config = ConfigDict(extra="forbid")

    profile: StudentProfile
    evidence: list[Evidence]
    warnings: list[str]


def _evidence(scores: OpenScores) -> list[Evidence]:
    out = [
        Evidence(field=f"weights.{w.term}", value=w.weight, quote=w.evidence)
        for w in scores.weights
        if w.evidence
    ]
    out += [
        Evidence(field=f"work_context.{c.dimension}", value=c.level, quote=c.evidence)
        for c in scores.work_context
    ]
    out += [
        Evidence(
            field=f"deal_breakers.{d.dimension}",
            value=f"{d.direction} {d.level:g}",
            quote=d.evidence,
        )
        for d in scores.deal_breakers
    ]
    out += [
        Evidence(field=f"skills.{s.skill}", value=s.level, quote=s.evidence)
        for s in scores.skills
    ]
    return out


def build_profile(
    answers: AssessmentAnswers,
    client=None,
    embed_query: Callable[[str], list[float]] | None = None,
) -> ProfileDraft:
    """Build a profile draft. Raises ValueError if Likert answers are
    incomplete or invalid; Claude and Voyage failures become warnings.
    client is an anthropic.Anthropic; embed_query embeds one query text."""
    likert = score_likert(answers.likert)
    warnings: list[str] = []

    try:
        scores, scoring_warnings = score_open_answers(answers.open, client)
        warnings += scoring_warnings
    except ScoringError as error:
        warnings.append(
            f"Your written answers could not be scored ({error}). Please set "
            "your priorities, workplace and skills on the review page."
        )
        scores = OpenScores(weights=[], work_context=[], deal_breakers=[], skills=[])

    weights = {t: DEFAULT_WEIGHTS[t] for t in DEFAULT_WEIGHTS}
    for w in scores.weights:
        weights[w.term] = w.weight
    if not any(weights.values()):
        warnings.append("Every priority came out as 0, so equal priorities are used.")
        weights = dict(DEFAULT_WEIGHTS)

    calling_embedding = None
    calling = answers.open.get(OpenPrompt.CALLING, "").strip()
    if calling:
        embed_query = embed_query or (lambda text: embed([text], "query")[0])
        try:
            calling_embedding = embed_query(calling)
        except EmbeddingError as error:
            warnings.append(
                f"Your calling answer could not be processed ({error}), so "
                "matches will not use it."
            )

    profile = StudentProfile(
        interests=likert[Construct.INTERESTS],
        work_values=likert[Construct.WORK_VALUES],
        work_styles=likert[Construct.WORK_STYLES],
        weights=weights,
        work_context={c.dimension: c.level for c in scores.work_context},
        deal_breakers=[
            {"dimension": d.dimension, d.direction: d.level}
            for d in scores.deal_breakers
        ],
        skills={s.skill: s.level for s in scores.skills},
        min_salary=answers.min_salary,
        calling_embedding=calling_embedding,
    )
    return ProfileDraft(profile=profile, evidence=_evidence(scores), warnings=warnings)
