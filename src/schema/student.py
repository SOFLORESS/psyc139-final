"""What a student brings to matching, beyond the shared Profile.

The shared Profile (interests, work values, work styles) is scored for both
students and jobs. The rest is student-only and mostly comes from the
open-ended answers (Bolles' flower petals, the calling question):

* weights: how much each part of fit counts, set from the student's own
  definition of success. Someone who cares most about meaning weights
  calling and values; someone who cares most about the work itself weights
  interests and skills.
* work_context: how much of each work context the student wants (0 = none,
  1 = constant), only for the items they spoke to.
* deal_breakers: work context limits a job must not cross, e.g. "no more than
  occasional time outdoors". Jobs that cross one are filtered out.
* min_salary: the lowest median yearly wage (US dollars) the student will
  consider, from the salary petal. Jobs below it are filtered out.
* skills: how strong the student is in each skill they named (0-1).
* calling_embedding: the Voyage embedding of the student's calling answer
  (input_type "query").
"""

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, model_validator

from src.embeddings import DIMENSIONS
from src.schema.profile import Profile, Skill, WorkContext


class Term(StrEnum):
    """The parts of person-job fit that make up a match score."""

    INTERESTS = "interests"  # RIASEC congruence
    WORK_VALUES = "work_values"  # needs-supplies fit
    WORK_STYLES = "work_styles"  # demands-abilities fit
    ENVIRONMENT = "environment"  # work context preferences (Bolles)
    SKILLS = "skills"  # demands-abilities fit
    CALLING = "calling"  # calling statement vs. the job's tasks


# Equal (unit) weights until the student's success ranking sets their own.
# With no data to fit weights, unit weighting predicts nearly as well as
# fitted weights (Dawes, 1979, "The robust beauty of improper linear models").
DEFAULT_WEIGHTS: dict[Term, float] = {term: 1 / len(Term) for term in Term}


class ContextLimit(BaseModel):
    """A deal-breaker: a job's level of one work context must stay in range."""

    model_config = ConfigDict(extra="forbid")

    dimension: WorkContext
    at_most: float | None = Field(default=None, ge=0.0, le=1.0)
    at_least: float | None = Field(default=None, ge=0.0, le=1.0)

    @model_validator(mode="after")
    def _has_a_bound(self) -> "ContextLimit":
        if self.at_most is None and self.at_least is None:
            raise ValueError("a deal-breaker needs at_most or at_least")
        if (
            self.at_most is not None
            and self.at_least is not None
            and self.at_least > self.at_most
        ):
            raise ValueError("at_least is above at_most")
        return self

    def allows(self, level: float) -> bool:
        if self.at_most is not None and level > self.at_most:
            return False
        return self.at_least is None or level >= self.at_least


class StudentProfile(Profile):
    """A student's full profile for matching."""

    weights: dict[Term, float] = Field(default_factory=lambda: dict(DEFAULT_WEIGHTS))
    work_context: dict[WorkContext, float] = Field(default_factory=dict)
    deal_breakers: list[ContextLimit] = Field(default_factory=list)
    min_salary: float | None = Field(default=None, ge=0)
    skills: dict[Skill, float] = Field(default_factory=dict)
    calling_embedding: list[float] | None = Field(
        default=None, min_length=DIMENSIONS, max_length=DIMENSIONS
    )

    @model_validator(mode="after")
    def _check(self) -> "StudentProfile":
        if any(w < 0 for w in self.weights.values()):
            raise ValueError("weights cannot be negative")
        if not any(w > 0 for w in self.weights.values()):
            raise ValueError("at least one weight must be positive")
        for name, scores in (
            ("work_context", self.work_context),
            ("skills", self.skills),
        ):
            if any(not 0.0 <= v <= 1.0 for v in scores.values()):
                raise ValueError(f"{name} scores must be between 0 and 1")
        return self
